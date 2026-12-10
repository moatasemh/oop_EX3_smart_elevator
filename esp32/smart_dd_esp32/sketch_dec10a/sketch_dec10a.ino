#include <WiFi.h>
#include <WebServer.h>
#include "cJSON.h"
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ==================== Wi-Fi Configuration ==================== */
const char* WIFI_SSID = "Moatasem_Hotspot";
const char* WIFI_PASS = "inter your password";

/* ==================== Static Embedded Limits ==================== */
#define MAX_ELEVATORS   8
#define MAX_FLOORS      128
#define MAX_QUEUE       48
#define MAX_PASSENGERS  64
#define MAX_ID_LEN      24

typedef struct {
    char id[MAX_ID_LEN];
    int floors[MAX_FLOORS];
    int num_floors;
    int initial_floor;
    double max_weight_kg;
    int max_persons;
    double door_open_s;
    double door_close_s;
    double max_speed;
    double acceleration;
    double mean_boarding_s;
} ElevatorCfg;

typedef struct {
    bool active;
    char request_id[MAX_ID_LEN];
    int src;
    int dst;
    double request_time_s;
    double weight_kg;
    bool picked_up;
    double pickup_time_s;
    int src_stop_idx;
    int dst_stop_idx;
} PassengerRec;

typedef struct {
    double time_s;
    int floor;
    int queue[MAX_QUEUE];
    int queue_len;
    int persons;
    double load_kg;
    PassengerRec passengers[MAX_PASSENGERS];
    int num_passengers;
} ElevatorRuntime;

typedef struct {
    int orig_idx;
    int floor;
} TaggedStop;

typedef struct {
    PassengerRec* rec;
    int src_cand_idx;
    int dst_cand_idx;
} MappedStop;

static ElevatorCfg g_cfgs[MAX_ELEVATORS];
static ElevatorRuntime g_rt[MAX_ELEVATORS];
static int g_num_elevators = 0;

static double g_alpha = 2.0;
static double g_beta = 1.0;
static double g_gamma = 1.0;
static double g_max_wait_s = 120.0;

WebServer server(80);

/* ==================== Kinematics & SmartDD Core (C) ==================== */
static int find_elevator_index(const char* id) {
    for (int i = 0; i < g_num_elevators; i++) {
        if (strcmp(g_cfgs[i].id, id) == 0) return i;
    }
    return -1;
}

static bool elevator_serves_floor(const ElevatorCfg* cfg, int floor) {
    for (int i = 0; i < cfg->num_floors; i++) {
        if (cfg->floors[i] == floor) return true;
    }
    return false;
}

static double travel_time(const ElevatorCfg* cfg, int f1, int f2) {
    int df = abs(f2 - f1);
    if (df == 0) return 0.0;
    double d_ramp = (cfg->max_speed * cfg->max_speed) / cfg->acceleration;
    if ((double)df >= d_ramp) {
        return ((double)df / cfg->max_speed) + (cfg->max_speed / cfg->acceleration);
    }
    return 2.0 * sqrt((double)df / cfg->acceleration);
}

static double stop_overhead(const ElevatorCfg* cfg) {
    return cfg->door_open_s + cfg->mean_boarding_s + cfg->door_close_s;
}

static void direction_profile(int start_floor, const int* stops, int len,
                              int* out_first_dir, int* out_reversals) {
    int first_dir = 0, prev_dir = 0, reversals = 0, prev_floor = start_floor;
    for (int i = 0; i < len; i++) {
        int delta = stops[i] - prev_floor;
        if (delta != 0) {
            int step_dir = (delta > 0) ? 1 : -1;
            if (first_dir == 0) {
                first_dir = step_dir;
            } else if (step_dir != prev_dir) {
                reversals++;
            }
            prev_dir = step_dir;
        }
        prev_floor = stops[i];
    }
    *out_first_dir = first_dir;
    *out_reversals = reversals;
}

static int build_candidate_and_mapping(const int* base_queue, int m, int src, int dst,
                                       int ins_i, int ins_j, int* cand_queue,
                                       int* orig_to_cand, int* out_new_src_idx,
                                       int* out_new_dst_idx) {
    TaggedStop tagged[MAX_QUEUE + 2];
    int total = 0;

    for (int k = 0; k < m; k++) {
        tagged[total].orig_idx = k;
        tagged[total].floor = base_queue[k];
        total++;
    }
    for (int k = total; k > ins_i; k--) tagged[k] = tagged[k - 1];
    tagged[ins_i].orig_idx = -1;
    tagged[ins_i].floor = src;
    total++;

    for (int k = total; k > ins_j; k--) tagged[k] = tagged[k - 1];
    tagged[ins_j].orig_idx = -2;
    tagged[ins_j].floor = dst;
    total++;

    int cand_len = 0;
    for (int k = 0; k < total; k++) {
        if (cand_len == 0 || tagged[k].floor != cand_queue[cand_len - 1]) {
            if (cand_len >= MAX_QUEUE) return -1;
            cand_queue[cand_len++] = tagged[k].floor;
        }
        int c_idx = cand_len - 1;
        if (tagged[k].orig_idx >= 0) {
            orig_to_cand[tagged[k].orig_idx] = c_idx;
        } else if (tagged[k].orig_idx == -1) {
            *out_new_src_idx = c_idx;
        } else {
            *out_new_dst_idx = c_idx;
        }
    }
    return cand_len;
}

static double evaluate_candidate(const ElevatorCfg* cfg, const ElevatorRuntime* rt,
                                 const int* cand_queue, int cand_len,
                                 const MappedStop* mapped, int num_mapped,
                                 double current_time, bool enforce_max_wait,
                                 bool enforce_direction) {
    bool has_onboard = false;
    int last_onboard_drop_idx = -1;
    for (int k = 0; k < num_mapped; k++) {
        if (mapped[k].rec->picked_up) {
            has_onboard = true;
            if (mapped[k].dst_cand_idx > last_onboard_drop_idx) {
                last_onboard_drop_idx = mapped[k].dst_cand_idx;
            }
        }
    }

    if (enforce_direction && has_onboard && rt->queue_len > 0) {
        int base_first_dir = 0, base_reversals = 0;
        direction_profile(rt->floor, rt->queue, rt->queue_len, &base_first_dir, &base_reversals);
        if (base_first_dir != 0) {
            int cand_first_dir = 0, cand_reversals = 0;
            int prefix_len = last_onboard_drop_idx + 1;
            if (prefix_len > cand_len) prefix_len = cand_len;
            direction_profile(rt->floor, cand_queue, prefix_len, &cand_first_dir, &cand_reversals);
            if (cand_first_dir != base_first_dir || cand_reversals > base_reversals) {
                return INFINITY;
            }
        }
    }

    int delta_persons[MAX_QUEUE] = {0};
    double delta_weight[MAX_QUEUE] = {0.0};
    int curr_persons = 0;
    double curr_weight = 0.0;

    for (int k = 0; k < num_mapped; k++) {
        const PassengerRec* p = mapped[k].rec;
        if (p->picked_up) {
            curr_persons += 1;
            curr_weight += p->weight_kg;
        } else {
            int s_idx = mapped[k].src_cand_idx;
            delta_persons[s_idx] += 1;
            delta_weight[s_idx] += p->weight_kg;
        }
        int d_idx = mapped[k].dst_cand_idx;
        delta_persons[d_idx] -= 1;
        delta_weight[d_idx] -= p->weight_kg;
    }

    if (curr_persons > cfg->max_persons || curr_weight > cfg->max_weight_kg) return INFINITY;

    for (int r = 0; r < cand_len; r++) {
        curr_persons += delta_persons[r];
        curr_weight += delta_weight[r];
        if (curr_persons > cfg->max_persons || curr_weight > cfg->max_weight_kg) return INFINITY;
    }

    double sim_time = (current_time > rt->time_s) ? current_time : rt->time_s;
    int curr_floor = rt->floor;
    double overhead = stop_overhead(cfg);
    double arrival_times[MAX_QUEUE];

    for (int r = 0; r < cand_len; r++) {
        sim_time += travel_time(cfg, curr_floor, cand_queue[r]);
        arrival_times[r] = sim_time;
        sim_time += overhead;
        curr_floor = cand_queue[r];
    }

    double sum_w = 0.0, sum_r = 0.0;
    double total_times[MAX_PASSENGERS];

    for (int k = 0; k < num_mapped; k++) {
        const PassengerRec* p = mapped[k].rec;
        double pickup_t = p->picked_up ? p->pickup_time_s : arrival_times[mapped[k].src_cand_idx];
        double w_k = pickup_t - p->request_time_s;
        if (w_k < 0.0) w_k = 0.0;
        if (!p->picked_up && enforce_max_wait && w_k > g_max_wait_s) return INFINITY;
        double r_k = arrival_times[mapped[k].dst_cand_idx] - pickup_t;
        if (r_k < 0.0) r_k = 0.0;
        sum_w += w_k;
        sum_r += r_k;
        total_times[k] = w_k + r_k;
    }

    double mu_w = sum_w / (double)num_mapped;
    double mu_r = sum_r / (double)num_mapped;
    double mu_d = mu_w + mu_r;

    double var_d = 0.0;
    for (int k = 0; k < num_mapped; k++) {
        double diff = total_times[k] - mu_d;
        var_d += diff * diff;
    }
    var_d /= (double)num_mapped;
    double sigma_d = sqrt((var_d > 0.0) ? var_d : 0.0);

    return (g_alpha * mu_w) + (g_beta * mu_r) + (g_gamma * sigma_d);
}

static bool search_best_tier(const PassengerRec* new_p, bool enforce_max_wait,
                             bool enforce_direction, int* best_elev_idx,
                             int* best_queue, int* best_queue_len,
                             int* best_i, int* best_j) {
    double best_cost = INFINITY;
    int best_len = MAX_QUEUE + 1;
    int chosen_e = -1, chosen_i = -1, chosen_j = -1;

    for (int e = 0; e < g_num_elevators; e++) {
        const ElevatorCfg* cfg = &g_cfgs[e];
        ElevatorRuntime* rt = &g_rt[e];

        if (!elevator_serves_floor(cfg, new_p->src) || !elevator_serves_floor(cfg, new_p->dst)) continue;
        if (rt->num_passengers >= MAX_PASSENGERS) continue;

        int m = rt->queue_len;
        int orig_src_idx[MAX_PASSENGERS];
        int orig_dst_idx[MAX_PASSENGERS];

        for (int p = 0; p < rt->num_passengers; p++) {
            PassengerRec* pr = &rt->passengers[p];
            if (pr->picked_up) {
                orig_src_idx[p] = -1;
                int d_idx = pr->dst_stop_idx;
                if (d_idx < 0 || d_idx >= m || rt->queue[d_idx] != pr->dst) {
                    for (int q = 0; q < m; q++) {
                        if (rt->queue[q] == pr->dst) { d_idx = q; break; }
                    }
                }
                orig_dst_idx[p] = d_idx;
            } else {
                int s_idx = pr->src_stop_idx;
                int d_idx = pr->dst_stop_idx;
                if (s_idx < 0 || d_idx <= s_idx || d_idx >= m ||
                    rt->queue[s_idx] != pr->src || rt->queue[d_idx] != pr->dst) {
                    s_idx = 0;
                    for (int q = 0; q < m; q++) {
                        if (rt->queue[q] == pr->src) { s_idx = q; break; }
                    }
                    d_idx = s_idx + 1;
                    for (int q = s_idx + 1; q < m; q++) {
                        if (rt->queue[q] == pr->dst) { d_idx = q; break; }
                    }
                }
                orig_src_idx[p] = s_idx;
                orig_dst_idx[p] = d_idx;
            }
        }

        for (int i = 0; i <= m; i++) {
            for (int j = i + 1; j <= m + 1; j++) {
                int cand_queue[MAX_QUEUE];
                int orig_to_cand[MAX_QUEUE];
                int new_src_idx = -1, new_dst_idx = -1;

                int cand_len = build_candidate_and_mapping(
                    rt->queue, m, new_p->src, new_p->dst, i, j,
                    cand_queue, orig_to_cand, &new_src_idx, &new_dst_idx
                );
                if (cand_len <= 0) continue;

                MappedStop mapped[MAX_PASSENGERS];
                int num_mapped = 0;
                for (int p = 0; p < rt->num_passengers; p++) {
                    mapped[num_mapped].rec = &rt->passengers[p];
                    mapped[num_mapped].src_cand_idx =
                        (orig_src_idx[p] >= 0) ? orig_to_cand[orig_src_idx[p]] : -1;
                    mapped[num_mapped].dst_cand_idx = orig_to_cand[orig_dst_idx[p]];
                    num_mapped++;
                }
                mapped[num_mapped].rec = (PassengerRec*)new_p;
                mapped[num_mapped].src_cand_idx = new_src_idx;
                mapped[num_mapped].dst_cand_idx = new_dst_idx;
                num_mapped++;

                double cost = evaluate_candidate(
                    cfg, rt, cand_queue, cand_len, mapped, num_mapped,
                    new_p->request_time_s, enforce_max_wait, enforce_direction
                );

                if (isfinite(cost)) {
                    bool better = false;
                    if (cost < best_cost - 1e-9) {
                        better = true;
                    } else if (fabs(cost - best_cost) <= 1e-9) {
                        if (cand_len < best_len) {
                            better = true;
                        } else if (cand_len == best_len && chosen_e >= 0) {
                            int cmp = strcmp(cfg->id, g_cfgs[chosen_e].id);
                            if (cmp < 0 || (cmp == 0 && (i < chosen_i || (i == chosen_i && j < chosen_j)))) {
                                better = true;
                            }
                        }
                    }

                    if (better) {
                        best_cost = cost;
                        best_len = cand_len;
                        chosen_e = e;
                        chosen_i = i;
                        chosen_j = j;
                        *best_elev_idx = e;
                        *best_queue_len = cand_len;
                        *best_i = i;
                        *best_j = j;
                        memcpy(best_queue, cand_queue, sizeof(int) * cand_len);
                    }
                }
            }
        }
    }
    return (chosen_e >= 0);
}

static int allocate_smart_dd(const PassengerRec* req, int* out_tier) {
    int best_e = -1, best_len = 0, best_i = 0, best_j = 0;
    int best_queue[MAX_QUEUE];

    bool found = search_best_tier(req, true, true, &best_e, best_queue, &best_len, &best_i, &best_j);
    int tier = 1;

    if (!found) {
        found = search_best_tier(req, false, true, &best_e, best_queue, &best_len, &best_i, &best_j);
        tier = 2;
    }
    if (!found) {
        found = search_best_tier(req, false, false, &best_e, best_queue, &best_len, &best_i, &best_j);
        tier = 3;
    }
    if (!found || best_e < 0) return -1;

    ElevatorRuntime* rt = &g_rt[best_e];
    int orig_to_cand[MAX_QUEUE];
    int new_src_idx = -1, new_dst_idx = -1;
    int final_len = build_candidate_and_mapping(
        rt->queue, rt->queue_len, req->src, req->dst, best_i, best_j,
        rt->queue, orig_to_cand, &new_src_idx, &new_dst_idx
    );

    for (int p = 0; p < rt->num_passengers; p++) {
        PassengerRec* pr = &rt->passengers[p];
        if (!pr->picked_up && pr->src_stop_idx >= 0) pr->src_stop_idx = orig_to_cand[pr->src_stop_idx];
        if (pr->dst_stop_idx >= 0) pr->dst_stop_idx = orig_to_cand[pr->dst_stop_idx];
    }

    rt->queue_len = final_len;
    PassengerRec added = *req;
    added.active = true;
    added.picked_up = false;
    added.pickup_time_s = req->request_time_s;
    added.src_stop_idx = new_src_idx;
    added.dst_stop_idx = new_dst_idx;
    rt->passengers[rt->num_passengers++] = added;

    *out_tier = tier;
    return best_e;
}

/* ==================== HTTP REST Endpoints ==================== */
void handle_health() {
    server.send(200, "application/json", "{\"status\":\"ok\",\"chip\":\"ESP32-S3\",\"algorithm\":\"SmartDD-C\"}");
}

void handle_init() {
    String body = server.arg("plain");
    cJSON* root = cJSON_Parse(body.c_str());
    if (!root) {
        server.send(400, "application/json", "{\"error\":\"Malformed JSON\"}");
        return;
    }

    cJSON* j_alpha = cJSON_GetObjectItemCaseSensitive(root, "alpha");
    cJSON* j_beta = cJSON_GetObjectItemCaseSensitive(root, "beta");
    cJSON* j_gamma = cJSON_GetObjectItemCaseSensitive(root, "gamma");
    cJSON* j_max_w = cJSON_GetObjectItemCaseSensitive(root, "max_wait_s");
    if (cJSON_IsNumber(j_alpha)) g_alpha = j_alpha->valuedouble;
    if (cJSON_IsNumber(j_beta)) g_beta = j_beta->valuedouble;
    if (cJSON_IsNumber(j_gamma)) g_gamma = j_gamma->valuedouble;
    if (cJSON_IsNumber(j_max_w)) g_max_wait_s = j_max_w->valuedouble;

    memset(g_cfgs, 0, sizeof(g_cfgs));
    memset(g_rt, 0, sizeof(g_rt));
    g_num_elevators = 0;

    cJSON* elevs = cJSON_GetObjectItemCaseSensitive(root, "elevators");
    cJSON* item = NULL;
    cJSON_ArrayForEach(item, elevs) {
        if (g_num_elevators >= MAX_ELEVATORS) break;
        ElevatorCfg* cfg = &g_cfgs[g_num_elevators];
        ElevatorRuntime* rt = &g_rt[g_num_elevators];

        cJSON* jid = cJSON_GetObjectItemCaseSensitive(item, "id");
        if (cJSON_IsString(jid)) strncpy(cfg->id, jid->valuestring, MAX_ID_LEN - 1);

        cJSON* jfloors = cJSON_GetObjectItemCaseSensitive(item, "floors");
        cJSON* jf = NULL;
        cfg->num_floors = 0;
        cJSON_ArrayForEach(jf, jfloors) {
            if (cJSON_IsNumber(jf) && cfg->num_floors < MAX_FLOORS) {
                cfg->floors[cfg->num_floors++] = jf->valueint;
            }
        }

        cfg->initial_floor = cJSON_GetObjectItemCaseSensitive(item, "initial_floor")->valueint;
        cfg->max_weight_kg = cJSON_GetObjectItemCaseSensitive(item, "max_weight_kg")->valuedouble;
        cfg->max_persons = cJSON_GetObjectItemCaseSensitive(item, "max_persons")->valueint;
        cfg->door_open_s = cJSON_GetObjectItemCaseSensitive(item, "door_open_s")->valuedouble;
        cfg->door_close_s = cJSON_GetObjectItemCaseSensitive(item, "door_close_s")->valuedouble;
        cfg->max_speed = cJSON_GetObjectItemCaseSensitive(item, "max_speed_floors_per_s")->valuedouble;
        cfg->acceleration = cJSON_GetObjectItemCaseSensitive(item, "acceleration_floors_per_s2")->valuedouble;
        cfg->mean_boarding_s = cJSON_GetObjectItemCaseSensitive(item, "mean_boarding_s")->valuedouble;

        rt->time_s = 0.0;
        rt->floor = cfg->initial_floor;
        rt->queue_len = 0;
        rt->persons = 0;
        rt->load_kg = 0.0;
        rt->num_passengers = 0;
        g_num_elevators++;
    }

    cJSON_Delete(root);
    Serial.printf("[ESP32-S3] /init => Initialized %d elevators\n", g_num_elevators);
    server.send(200, "application/json", "{\"status\":\"initialized\"}");
}

void handle_state() {
    String body = server.arg("plain");
    cJSON* root = cJSON_Parse(body.c_str());
    if (!root) {
        server.send(400, "application/json", "{\"error\":\"Malformed JSON\"}");
        return;
    }

    const char* eid = cJSON_GetObjectItemCaseSensitive(root, "elevator_id")->valuestring;
    int idx = find_elevator_index(eid);
    if (idx < 0) {
        cJSON_Delete(root);
        server.send(404, "application/json", "{\"error\":\"Unknown elevator_id\"}");
        return;
    }

    ElevatorRuntime* rt = &g_rt[idx];
    int old_len = rt->queue_len;
    int old_queue[MAX_QUEUE];
    memcpy(old_queue, rt->queue, sizeof(int) * old_len);

    rt->time_s = cJSON_GetObjectItemCaseSensitive(root, "time_s")->valuedouble;
    rt->floor = cJSON_GetObjectItemCaseSensitive(root, "floor")->valueint;
    rt->persons = cJSON_GetObjectItemCaseSensitive(root, "persons")->valueint;
    rt->load_kg = cJSON_GetObjectItemCaseSensitive(root, "load_kg")->valuedouble;

    cJSON* jq = cJSON_GetObjectItemCaseSensitive(root, "queue");
    rt->queue_len = 0;
    cJSON* q_item = NULL;
    cJSON_ArrayForEach(q_item, jq) {
        if (cJSON_IsNumber(q_item) && rt->queue_len < MAX_QUEUE) {
            rt->queue[rt->queue_len++] = q_item->valueint;
        }
    }

    int popped = old_len - rt->queue_len;
    bool prefix_shifted = (popped >= 0);
    if (prefix_shifted) {
        for (int k = 0; k < rt->queue_len; k++) {
            if (old_queue[popped + k] != rt->queue[k]) {
                prefix_shifted = false;
                break;
            }
        }
    }

    cJSON* jboarded = cJSON_GetObjectItemCaseSensitive(root, "boarded_request_ids");
    bool has_explicit_boarded = cJSON_IsArray(jboarded);

    PassengerRec kept[MAX_PASSENGERS];
    int kept_count = 0;

    for (int p = 0; p < rt->num_passengers; p++) {
        PassengerRec pr = rt->passengers[p];
        if (prefix_shifted) {
            if (pr.src_stop_idx >= 0) pr.src_stop_idx -= popped;
            if (pr.dst_stop_idx >= 0) pr.dst_stop_idx -= popped;

            if (!pr.picked_up) {
                if (has_explicit_boarded) {
                    cJSON* bid = NULL;
                    cJSON_ArrayForEach(bid, jboarded) {
                        if (cJSON_IsString(bid) && strcmp(bid->valuestring, pr.request_id) == 0) {
                            pr.picked_up = true;
                            pr.pickup_time_s = rt->time_s;
                            pr.src_stop_idx = -1;
                            break;
                        }
                    }
                } else if (pr.src_stop_idx < 0) {
                    pr.picked_up = true;
                    pr.pickup_time_s = rt->time_s;
                    pr.src_stop_idx = -1;
                }
            }
            if (!pr.picked_up || pr.dst_stop_idx >= 0) kept[kept_count++] = pr;
        } else {
            pr.src_stop_idx = -1;
            pr.dst_stop_idx = -1;
            bool dst_in_queue = false;
            for (int k = 0; k < rt->queue_len; k++) {
                if (rt->queue[k] == pr.dst) { dst_in_queue = true; break; }
            }
            if (!pr.picked_up) {
                if (has_explicit_boarded) {
                    cJSON* bid = NULL;
                    cJSON_ArrayForEach(bid, jboarded) {
                        if (cJSON_IsString(bid) && strcmp(bid->valuestring, pr.request_id) == 0) {
                            pr.picked_up = true;
                            pr.pickup_time_s = rt->time_s;
                            break;
                        }
                    }
                } else if (rt->floor == pr.src) {
                    pr.picked_up = true;
                    pr.pickup_time_s = rt->time_s;
                }
            }
            if (!pr.picked_up || (dst_in_queue && rt->floor != pr.dst)) kept[kept_count++] = pr;
        }
    }

    memcpy(rt->passengers, kept, sizeof(PassengerRec) * kept_count);
    rt->num_passengers = kept_count;

    cJSON_Delete(root);
    server.send(200, "application/json", "{\"status\":\"updated\"}");
}

void handle_allocate() {
    String body = server.arg("plain");
    cJSON* root = cJSON_Parse(body.c_str());
    if (!root) {
        server.send(400, "application/json", "{\"error\":\"Malformed JSON\"}");
        return;
    }

    PassengerRec new_p;
    memset(&new_p, 0, sizeof(PassengerRec));
    strncpy(new_p.request_id, cJSON_GetObjectItemCaseSensitive(root, "request_id")->valuestring, MAX_ID_LEN - 1);
    new_p.request_time_s = cJSON_GetObjectItemCaseSensitive(root, "time_s")->valuedouble;
    new_p.src = cJSON_GetObjectItemCaseSensitive(root, "src")->valueint;
    new_p.dst = cJSON_GetObjectItemCaseSensitive(root, "dst")->valueint;

    cJSON* jw = cJSON_GetObjectItemCaseSensitive(root, "weight_kg");
    new_p.weight_kg = cJSON_IsNumber(jw) ? jw->valuedouble : 75.0;
    cJSON_Delete(root);

    unsigned long t0 = micros();
    int tier = 1;
    int chosen_idx = allocate_smart_dd(&new_p, &tier);
    unsigned long elapsed_us = micros() - t0;

    if (chosen_idx < 0) {
        server.send(422, "application/json", "{\"error\":\"No feasible elevator\"}");
        return;
    }

    Serial.printf("[ESP32-S3] /allocate %s (%d -> %d) => %s (Tier %d, %lu us)\n",
                  new_p.request_id, new_p.src, new_p.dst,
                  g_cfgs[chosen_idx].id, tier, elapsed_us);

    cJSON* resp_obj = cJSON_CreateObject();
    cJSON_AddStringToObject(resp_obj, "request_id", new_p.request_id);
    cJSON_AddStringToObject(resp_obj, "elevator_id", g_cfgs[chosen_idx].id);
    cJSON_AddNumberToObject(resp_obj, "tier", tier);
    cJSON_AddNumberToObject(resp_obj, "compute_us", (double)elapsed_us);
    cJSON* q_arr = cJSON_CreateIntArray(g_rt[chosen_idx].queue, g_rt[chosen_idx].queue_len);
    cJSON_AddItemToObject(resp_obj, "queue", q_arr);

    char* resp_str = cJSON_PrintUnformatted(resp_obj);
    cJSON_Delete(resp_obj);
    server.send(200, "application/json", resp_str);
    free(resp_str);
}

void setup() {
    Serial.begin(115200);
    delay(1500);

    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    Serial.print("Connecting to Wi-Fi");
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println();
    Serial.print("ESP32-S3 Ready! IP Address: http://");
    Serial.println(WiFi.localIP());

    server.on("/health", HTTP_GET, handle_health);
    server.on("/init", HTTP_POST, handle_init);
    server.on("/state", HTTP_POST, handle_state);
    server.on("/allocate", HTTP_POST, handle_allocate);
    server.begin();
    Serial.println("HTTP SmartDD Server listening on port 80...");
}

void loop() {
    server.handleClient();
}