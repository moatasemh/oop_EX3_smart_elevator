# 2. Optimization Problem Definition

## 2.1 Problem Statement
The core challenge in a Destination Dispatch elevator system is to dynamically assign an incoming passenger request (Origin \(s\), Destination \(d\)) to the optimal elevator at the exact time of request \(t_0\). The problem is formulated as a **Constrained Multi-Objective Optimization** problem.

Unlike traditional "up/down" button systems, where passengers board the first available car, our system must decide:
1. Which elevator \(e\) should serve the request.
2. Exactly where in the elevator's planned stop queue to insert the pickup (\(s\)) and dropoff (\(d\)) stops.

## 2.2 Decision Variables
At time \(t_0\), when a new request arrives, the decision variable is a discrete 3-tuple:
\[
x = (e, i, j)
\]
Where:
- \(e \in E_{\text{eligible}}\): The specific elevator chosen.
- \(i \in \{0, \dots, m\}\): The index in elevator \(e\)'s current stop queue \(Q_e\) where the pickup \(s\) will be inserted.
- \(j \in \{i+1, \dots, m+1\}\): The index where the dropoff \(d\) will be inserted.

*(Note: The queue \(Q_e\) has \(m\) stops. We enforce \(i < j\) to ensure the causal constraint that a passenger is picked up before being dropped off).*

## 2.3 Objective Function
We formulate a multi-objective cost function \(J(x)\) to minimize. To ensure all terms share the same unit (seconds) and to prevent "starvation" (unfairness), we combine the mean wait time, mean ride time, and the standard deviation of the total service time:

\[
\min_{x} J(x) = \alpha \cdot \mu_W(x) + \beta \cdot \mu_R(x) + \gamma \cdot \sigma_D(x)
\]

Where:
- \(\mu_W(x)\): The mean **Wait Time** (time from request to pickup) of all \(N\) affected passengers.
- \(\mu_R(x)\): The mean **Ride Time** (time from pickup to dropoff) of all \(N\) affected passengers.
- \(\sigma_D(x)\): The **Standard Deviation** of the Total Time (\(D_k = W_k + R_k\)). This acts as a **Fairness Metric**. By minimizing variance, we prevent a scenario where one passenger waits 3 minutes just to save 5 seconds for five other passengers.
- \(\alpha, \beta, \gamma \ge 0\): Tunable hyperparameters that define the trade-off between waiting, riding, and fairness (default: \(\alpha=2.0, \beta=1.0, \gamma=1.0\)).

## 2.4 Hard Constraints
The optimization is subject to several strict constraints. If a candidate \(x\) violates any of these, its cost is set to infinity (infeasible):

1. **Route Eligibility**: \(e\) must physically serve both floor \(s\) and floor \(d\).
2. **Causal Ordering**: Pickup index must be strictly before dropoff index (\(i < j\)).
3. **Physical Capacity**: At every segment \(u\) of the new candidate route, the number of passengers \(n_e(u)\) must not exceed \(C_{\max, e}\), and the total weight must not exceed \(M_{\max, e}\).
4. **Committed Direction**: If the elevator has onboard passengers, it cannot reverse its direction until all onboard passengers have reached their destinations.
5. **Rawlsian SLA (Tier-1)**: No passenger may wait longer than \(W_{\max}\) (default 120s). *If violated under extreme load, the system relaxes this via Tier-2/Tier-3 logic, but preserves Constraints 3 & 4 absolutely.*