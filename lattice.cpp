#include <math.h>
#include <stdlib.h>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

// Standard normal upper tail. Subtract two upper tails for positive z so
// small probabilities are not lost by subtracting numbers close to one.
static double tail(double z) { return 0.5 * erfc(z / sqrt(2.0)); }
static double mass(double lo, double hi) {
    return lo < 0 ? tail(-hi) - tail(-lo) : tail(lo) - tail(hi);
}

// European through vest, then American with an optional forced-exercise
// threshold. The price gate is observed once at vest. n counts ONLY the
// post-vesting binomial steps. Rates and volatility enter as annual decimals.
extern "C" EXPORT double vest_price(double spot, double strike, double rate,
    double vol, double dividend, int term, int vest, double gate,
    double multiple, int n) {
    if (!(spot >= 1e-8 && spot <= 1e7 && strike >= 1e-8 && strike <= 1e7 &&
          rate >= 0 && rate <= .30 && dividend >= 0 && dividend <= .30 &&
          vol >= .01 && vol <= 2 && gate >= 0 && gate <= 1e9 &&
          (multiple == 0 || (multiple >= 1 && multiple <= 20))) ||
          term < 1 || term > 240 || vest < 1 || vest > term ||
          n < 1 || n > 2400) return -1;

    const double v = vest / 12.0;
    const double sd = vol * sqrt(v);
    const double mu = log(spot) + (rate - dividend) * v - sd * sd / 2;
    const double prepaid = spot * exp(-dividend * v);
    const double discount = exp(-rate * v);
    const bool forced = multiple > 0;
    const double boundary = forced ? strike * multiple : strike;

    // If vest coincides with maturity or every qualifying path must exercise
    // immediately, integrate the truncated intrinsic payoff exactly. With a
    // 1x trigger a later continuous crossing at strike pays zero.
    if (term == vest || multiple == 1 || (forced && gate >= boundary)) {
        const double z = (log(fmax(strike, gate)) - mu) / sd;
        return fmax(0., prepaid * tail(z - sd) - strike * discount * tail(z));
    }
    const double dt = (term - vest) / (12.0 * n);
    // Reciprocal factors exp(+/-h). Match BOTH risk-neutral stock moments,
    // including carry, so a small volatility cannot collapse the variance.
    // 2 cosh(h) = exp((r-q+vol^2)dt) + exp(-(r-q)dt).
    const double drift = (rate-dividend)*dt;
    const double half = sinh(drift/2);
    const double h = 2*asinh(sqrt(half*half + exp(drift)*expm1(vol*vol*dt)/4));
    const double p = expm1(drift + h) / expm1(2*h);
    if (!(p > 0 && p < 1)) return -1;
    const double up = exp(-rate*dt)*p, down = exp(-rate*dt)*(1-p);

    // Anchor log node 0 exactly at the exercise threshold (otherwise strike).
    // The vest-date integration window covers both the probability and stock
    // weighted normal distributions to at least nine standard deviations.
    const double anchor = log(boundary);
    const int lo = (int)floor((mu - 9*sd - anchor)/h);
    const int hi = (int)ceil((mu + (9+sd)*sd - anchor)/h);
    const int size = hi - lo + 1 + 2*n;
    double* values = (double*)malloc(2 * size * sizeof(double));
    if (!values) return -1;
    double* intrinsic = values + size;
    for (int j=0; j<size; ++j) {
        int index = lo - n + j;
        const double stock = index == 0 ? boundary : exp(anchor + index*h);
        values[j] = intrinsic[j] = fmax(0., stock - strike);
    }
    // One overlapping tree for every vest-date grid point. The forward scan
    // reads the old left neighbour from a register before overwriting it.
    for (int k=1; k<=n; ++k) {
        double left = values[k-1];
        const int end = forced && n-lo < size-k ? n-lo : size-k;
        for (int j=k; j<end; ++j) {
            double continuation = down*left + up*values[j+1];
            left = values[j];
            values[j] = fmax(intrinsic[j], continuation);
        }
    }

    // Integrate the line through each pair of neighbouring vest-date prices
    // under GBM. Clip the integration interval, not the nodes, at the gate.
    const double gateZ = gate > 0 ? (log(gate)-mu)/sd : -INFINITY;
    double result = 0;
    for (int i=lo; i<hi; ++i) {
        const double a = anchor+i*h;
        const double z0 = fmax(gateZ,(a-mu)/sd), z1 = (a+h-mu)/sd;
        if (z1 <= z0) continue;
        const int j = i-lo+n;
        const double slope = (values[j+1]-values[j]) / (exp(a)*expm1(h));
        const double intercept = values[j] - slope*exp(a);
        result += slope*prepaid*mass(z0-sd,z1-sd)
                + intercept*discount*mass(z0,z1);
    }
    free(values);
    return result;
}
