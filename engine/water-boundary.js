/**
 * An exact allocation witness for the two discontinuous water decisions:
 * did the tank empty, and was any demand left unmet? It never decides by
 * distance to zero. The public ledger and ordinary arithmetic remain Number.
 */

// Every limiting ratio in this calendar is a ratio of integer half-kilograms.
// The largest possible denominator is 2 * 20 kg * 128 people * 1000 sols.
// Recover such a rational only when its quotient rounds to this very Number.
// Adjacent binary64 inputs cannot both round-trip as the same rational.
function parts(rate) {
  const bound = 2 * 20 * 128 * 1000;
  let [a,b,c,d] = [0,1,1,0], x = rate;
  for (;;) {
    const i = Math.floor(x);
    const p = a + i*c, q = b + i*d;
    if (!Number.isSafeInteger(q) || q > bound) break;
    if (p/q === rate) return [BigInt(p), BigInt(q)];
    [a,b,c,d] = [c,d,p,q];
    x = 1/(x-i);
  }
  // Outside the bounded rational set use the input's round-trip decimal.
  const [digits, exponent='0'] = String(rate).split('e');
  const [whole, fraction=''] = digits.split('.');
  return [BigInt(whole+fraction), 10n ** BigInt(fraction.length-Number(exponent))];
}

function ratio(n, d) {
  if (n === 0n) return 0;
  if (Number.isSafeInteger(Number(n)) && Number.isSafeInteger(Number(d)))
    return Number(n)/Number(d);
  // Division as a decimal string also supports finite subnormal inputs,
  // whose exact decimal denominator may be larger than Number.MAX_VALUE.
  return Number(String(n * (10n ** 350n) / d) + 'e-350');
}

export function waterBoundary(rate, initial) {
  const [p,q] = parts(rate);
  const loss = q-p, unit = 2n*q;
  let stock = BigInt(initial)*unit;
  return function check(open, output, residents, crops, capacity, cap, allocated) {
    const garden = BigInt(2*crops)*q;
    const gross = BigInt(2*residents);
    const needed = gross*loss;
    const target = BigInt(cap)*unit-stock+garden+needed;
    const limit = BigInt(capacity)*unit;
    const made = limit < target ? limit : target;
    const available = stock+made;
    const servedGarden = garden < available ? garden : available;
    const remainder = available-servedGarden;
    const residentNet = needed < remainder ? needed : remainder;
    stock = remainder-residentNet;
    const unmet = servedGarden < garden || residentNet < needed;
    const used = allocated.waterResidentUsed + allocated.waterGreenhouseUsed;
    const balance = open + output + allocated.waterResidentUsed*rate - used;
    if ((used < residents+crops) === unmet && balance >= 0 &&
        (balance === 0) === (stock === 0n)) return null;

    // A different classification requires a fresh projection of the whole
    // transaction, including separately formed gross shortage and closing
    // stock. No negative value or small positive shortage is erased.
    const residentDen = 2n*loss;
    const waterResidentUsed = loss ? ratio(residentNet, residentDen) : residents;
    const waterGreenhouseUsed = ratio(servedGarden, unit);
    return {
      waterResidentUsed, waterGreenhouseUsed,
      produced: ratio(made, unit),
      recycled: loss ? ratio(residentNet*p, residentDen*q) : residents,
      balance: ratio(stock, unit),
      shortfall: ratio(garden-servedGarden, unit)+(loss ? ratio(needed-residentNet, residentDen) : 0),
    };
  };
}
