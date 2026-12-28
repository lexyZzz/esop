#include <math.h>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

// Cox-Ross-Rubinstein. A price gate is observed at the tranche's vest date.
// Pre-vesting service survival is applied to quantities, never to unit FV.
extern "C" EXPORT double price(double spot, double strike, double rate, double vol,
    double dividend, int term, int vest, double gate, double multiple, int substeps) {
    const int n = term * substeps;
    if (n > 2400 || vest < 0 || vest > term || substeps < 1 || n <= 0) return -1;
    const double dt = 1.0 / (12 * substeps);
    const double u = exp(vol * sqrt(dt)), d = 1/u;
    const double p = (exp((rate-dividend)*dt) - d)/(u-d);
    if (p < 0 || p > 1) return -1;
    const double up = p * exp(-rate*dt), down = (1-p)*exp(-rate*dt);
    double values[2401] = {};
    for (int i=n; i>=0; --i) {
        double stock = spot * pow(d, i);
        for (int j=0; j<=i; ++j, stock*=u*u) {
            double continuation = i==n ? 0 : down*values[j]+up*values[j+1];
            if (i >= vest*substeps) {
                double intrinsic = stock > strike ? stock-strike : 0;
                if (multiple > 0 && stock >= multiple*strike)
                    continuation = intrinsic;
                else if (intrinsic > continuation)
                    continuation = intrinsic;
                if (i == vest*substeps && stock < gate*(1-1e-12)) continuation = 0;
            }
            values[j] = continuation;
        }
    }
    return values[0];
}
