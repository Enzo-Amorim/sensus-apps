/* SPDX-License-Identifier: MIT */
#include "nb.h"

/* The cosine of an angle between -90 and 90 degrees, given in millionths of a degree. There is no math library on the
 * unit; this series is exact to five places over that range, far more than a "has the car moved" needs. */
static double cosine(i32 micro)
{
  double x = (double)micro * (3.14159265358979323846 / 180e6), q = x * x;
  return 1 - q / 2 * (1 - q / 12 * (1 - q / 30 * (1 - q / 56 * (1 - q / 90))));
}

int nb_further(i32 lat1, i32 lon1, i32 lat2, i32 lon2, u32 metres)
{
  /* one millionth of a degree of latitude is 0.11132 m; of longitude, that times the cosine of the latitude */
  double dy = ((double)lat2 - (double)lat1) * 0.11132, dl = (double)lon2 - (double)lon1, dx, limit = (double)metres;
  if (dl > 180e6) dl -= 360e6;
  if (dl < -180e6) dl += 360e6;
  dx = dl * 0.11132 * cosine(lat1 / 2 + lat2 / 2);
  return dx * dx + dy * dy > limit * limit;
}
