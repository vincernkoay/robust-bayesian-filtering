# Four papers behind the experiment

The experiment separates two questions. How much error does a finite set of particles introduce? How much does the assumed distribution of sensor errors matter? The first comparison holds the measurement model fixed. The second holds the filtering algorithm fixed.

## 1. Establish a reference solution

R. E. Kalman (1960). [A New Approach to Linear Filtering and Prediction Problems](https://doi.org/10.1115/1.3662552). *Journal of Basic Engineering*, 82(1), 35–45.

Kalman derives a recursion for the estimation error covariance and uses it to obtain the optimal linear filter. Our reference case tracks position and velocity from noisy position measurements. With a Gaussian initial state, linear dynamics and correctly specified Gaussian noise, the Kalman filter gives the exact filtering distribution. This makes it a useful check on the Gaussian particle filter before introducing sensor faults.

## 2. Approximate the filtering distribution

N. J. Gordon, D. J. Salmond and A. F. M. Smith (1993). [Novel approach to nonlinear/non-Gaussian Bayesian state estimation](https://doi.org/10.1049/ip-f-2.1993.0015). *IEE Proceedings F – Radar and Signal Processing*, 140(2), 107–113.

The bootstrap filter represents the state distribution with random samples. The paper illustrates the method with bearings-only tracking. We use a linear, one-dimensional motion model so that both particle filters can propagate the same Gaussian dynamics. Switching from Gaussian to Student’s *t* observation weights isolates the effect of the likelihood, subject to Monte Carlo error.

## 3. Change the sensor model

M. Roth, E. Özkan and F. Gustafsson (2013). [A Student’s t filter for heavy tailed process and measurement noise](https://doi.org/10.1109/ICASSP.2013.6638770). *IEEE ICASSP*, 5770–5774. [University postprint](https://urn.kb.se/resolve?urn=urn:nbn:se:liu:diva-93704).

Section 3.2 develops an approximate Student’s *t* filter for heavy-tailed process and measurement noise. Our bootstrap filter keeps Gaussian process noise and uses a Student’s *t* likelihood only for observed positions. For three degrees of freedom, the variance equals three times the squared scale. To match nominal sensor variance $R$, we set the scale to $\sqrt{R/3}$.

Matching variances changes both the peak and the tails of the density. Bias and outages test different failure modes. Neither particle filter estimates a persistent sensor offset, and during an outage there is no observation to reweight the particles.

## 4. Check uncertainty as well as position error

T. Gneiting and A. E. Raftery (2007). [Strictly Proper Scoring Rules, Prediction, and Estimation](https://doi.org/10.1198/016214506000001437). *Journal of the American Statistical Association*, 102(477), 359–378. [Author-hosted PDF](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf).

Section 6.2, equation (43), scores a central interval $[l,u]$ with nominal coverage $1-\alpha$ against a realized value $x$.

$$
\mathrm{IS}_{\alpha}(l,u;x) = (u-l) + \frac{2}{\alpha}\left[\max(l-x,0)+\max(x-u,0)\right].
$$

Lower scores reward narrower intervals and penalize misses by distance. For a 95% interval, a miss by one unit adds 40 units to the width term. We score the **simulated true position** at the update time against 50%, 80% and 95% filtering intervals. Compare filters at each level separately and read the score alongside empirical coverage and mean width. Position RMSE and time to recovery address separate questions about tracking accuracy and persistence of errors.
