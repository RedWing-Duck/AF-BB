# Premium-sensor comparison (criteria eeb3c5f, code c77ba35, calibration code a96d35a, 900 trials per condition pooled over 3 seeds)

## Criteria

| criterion | result | detail |
|---|---|---|
| P1-independent-silent: cheap-arbiter silent error rate / premium-single's <= 1 in each | FAIL | noise_ind: 0.294 (0.292-0.295); specular_ind: 0.419 (0.416-0.421); scatter_ind: 1.400 (1.388-1.413) |
| P2-availability: cheap-arbiter availability >= premium-single's in each | PASS | contamination: 1.000 vs 0.067; internal: 1.000 vs 0.067 |
| P3-healthy-accuracy: cheap-arbiter RMSE / premium-single RMSE (usable pixels), reported | reported | 1.292 (1.262-1.324) |
| P4-common-mode: expectation: no arm catches (handles >= 50% of affected pixels), reported | reported; expectation did not hold | noise_cm premium-single: handled 0.863 (caught); noise_cm premium-dual-f0: handled 0.984 (caught); noise_cm cheap-arbiter: handled 0.046 (not caught); specular_cm premium-single: handled 0.484 (not caught); specular_cm premium-dual-f0: handled 0.643 (caught); specular_cm cheap-arbiter: handled 0.001 (not caught); scatter_cm premium-single: handled 0.437 (not caught); scatter_cm premium-dual-f0: handled 0.670 (caught); scatter_cm cheap-arbiter: handled 0.001 (not caught); sun_cm premium-single: handled 1.000 (caught); sun_cm premium-dual-f0: handled 1.000 (caught); sun_cm cheap-arbiter: handled 0.054 (not caught) |

## Criteria per seed

| seed | P1-independent-silent | P2-availability | P3-healthy-accuracy | P4-common-mode |
|---|---|---|---|---|
| 20263401 | FAIL: noise_ind: 0.292 (0.289-0.295); specular_ind: 0.415 (0.410-0.421); scatter_ind: 1.399 (1.382-1.417) | PASS: contamination: 1.000 vs 0.067; internal: 1.000 vs 0.067 | 1.288 (1.236-1.349) | expectation did not hold |
| 20263402 | FAIL: noise_ind: 0.299 (0.296-0.303); specular_ind: 0.429 (0.424-0.435); scatter_ind: 1.442 (1.422-1.462) | PASS: contamination: 1.000 vs 0.067; internal: 1.000 vs 0.067 | 1.318 (1.265-1.376) | expectation did not hold |
| 20263403 | FAIL: noise_ind: 0.289 (0.288-0.291); specular_ind: 0.411 (0.409-0.413); scatter_ind: 1.359 (1.337-1.380) | PASS: contamination: 1.000 vs 0.067; internal: 1.000 vs 0.067 | 1.273 (1.225-1.330) | expectation did not hold |

## healthy

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - |
| premium-dual-f0 | 0.0002 (0.0001-0.0002) | 0.8907 | 1.000 | 0.0118 | 0.0129 | 0.0116 | - | 0/0 | - |
| cheap-arbiter | 0.0244 (0.0243-0.0244) | 1.0000 | 1.000 | 0.0188 | 0.0304 | 0.0156 | - | 0/0 | - |
| cheap-arbiter-raw | 0.0448 (0.0448-0.0449) | 1.0000 | 1.000 | 0.0243 | 0.0303 | 0.0230 | - | 0/0 | - |
| cheap-A-only | 0.0244 (0.0243-0.0244) | 1.0000 | 1.000 | 0.0188 | 0.0304 | 0.0156 | - | 0/0 | - |

## noise_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0065 (0.0061-0.0069) | 0.0579 | 1.000 | 0.0191 | 0.0187 | 0.0192 | 0.942 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1606 (0.1604-0.1609) | 1.0000 | 1.000 | 0.1754 | 0.3395 | 0.1197 | 0.992 | 900/900 | 0 (0 ms) |
| cheap-arbiter-raw | 0.1697 (0.1695-0.1700) | 1.0000 | 1.000 | 0.1937 | 0.3612 | 0.1394 | 0.992 | 900/900 | 0 (0 ms) |
| cheap-A-only | 0.6992 (0.6979-0.7006) | 1.0000 | 1.000 | 0.3527 | 0.4546 | 0.3293 | 0.000 | 0/900 | never |

## noise_ind_rel

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.3351 (0.3340-0.3361) | 0.4380 | 1.000 | 0.0540 | 0.0522 | 0.0542 | 0.562 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0135 (0.0129-0.0141) | 0.2670 | 1.000 | 0.0201 | 0.0211 | 0.0199 | 0.733 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1606 (0.1604-0.1609) | 1.0000 | 1.000 | 0.1754 | 0.3395 | 0.1197 | 0.992 | 900/900 | 0 (0 ms) |
| cheap-arbiter-raw | 0.1697 (0.1695-0.1700) | 1.0000 | 1.000 | 0.1937 | 0.3612 | 0.1394 | 0.992 | 900/900 | 0 (0 ms) |
| cheap-A-only | 0.6992 (0.6979-0.7006) | 1.0000 | 1.000 | 0.3527 | 0.4546 | 0.3293 | 0.000 | 0/900 | never |

## noise_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.1819 (0.1793-0.1847) | 0.0162 | 1.000 | 0.0424 | 0.0308 | 0.0466 | 0.984 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.6941 (0.6929-0.6953) | 1.0000 | 1.000 | 0.3525 | 0.4547 | 0.3289 | 0.046 | 0/900 | never |
| cheap-arbiter-raw | 0.7926 (0.7918-0.7934) | 1.0000 | 1.000 | 0.3882 | 0.4820 | 0.3672 | 0.046 | 0/900 | never |
| cheap-A-only | 0.6992 (0.6979-0.7006) | 1.0000 | 1.000 | 0.3527 | 0.4546 | 0.3293 | 0.000 | 0/900 | never |

## specular_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0002 (0.0001-0.0003) | 0.7339 | 1.000 | 0.0123 | 0.0129 | 0.0122 | 0.999 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.0370 (0.0369-0.0371) | 1.0000 | 1.000 | 0.1166 | 0.1197 | 0.1160 | 0.992 | 900/900 | 0 (0 ms) |
| cheap-arbiter-raw | 0.0554 (0.0554-0.0555) | 1.0000 | 1.000 | 0.1192 | 0.1217 | 0.1187 | 0.992 | 900/900 | 0 (0 ms) |
| cheap-A-only | 0.1907 (0.1898-0.1917) | 1.0000 | 1.000 | 1.1670 | 0.2817 | 1.2695 | 0.000 | 0/900 | never |

## specular_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0697 (0.0693-0.0701) | 0.7865 | 1.000 | 0.7147 | 0.0828 | 0.7711 | 0.643 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1907 (0.1898-0.1917) | 1.0000 | 1.000 | 1.1670 | 0.2817 | 1.2695 | 0.001 | 0/900 | never |
| cheap-arbiter-raw | 0.1980 (0.1972-0.1989) | 1.0000 | 1.000 | 1.1674 | 0.2842 | 1.2698 | 0.001 | 0/900 | never |
| cheap-A-only | 0.1907 (0.1898-0.1917) | 1.0000 | 1.000 | 1.1670 | 0.2817 | 1.2695 | 0.000 | 0/900 | never |

## scatter_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0013 (0.0012-0.0014) | 0.8248 | 1.000 | 0.0120 | 0.0134 | 0.0118 | 0.970 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.0798 (0.0791-0.0805) | 1.0000 | 1.000 | 0.1445 | 0.3524 | 0.0275 | 0.808 | 900/900 | 1 (33 ms) |
| cheap-arbiter-raw | 0.0940 (0.0934-0.0945) | 1.0000 | 1.000 | 0.1467 | 0.3557 | 0.0326 | 0.808 | 900/900 | 1 (33 ms) |
| cheap-A-only | 0.1142 (0.1133-0.1152) | 1.0000 | 1.000 | 0.1655 | 0.3992 | 0.0412 | 0.000 | 0/900 | never |

## scatter_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0366 (0.0363-0.0370) | 0.8547 | 1.000 | 0.0644 | 0.1821 | 0.0205 | 0.670 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1142 (0.1133-0.1152) | 1.0000 | 1.000 | 0.1655 | 0.3992 | 0.0412 | 0.001 | 0/900 | never |
| cheap-arbiter-raw | 0.1280 (0.1271-0.1288) | 1.0000 | 1.000 | 0.1663 | 0.3999 | 0.0437 | 0.001 | 0/900 | never |
| cheap-A-only | 0.1142 (0.1133-0.1152) | 1.0000 | 1.000 | 0.1655 | 0.3992 | 0.0412 | 0.000 | 0/900 | never |

## sun_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0001 (0.0001-0.0001) | 0.4590 | 1.000 | 0.0115 | 0.0133 | 0.0113 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.0916 (0.0914-0.0919) | 1.0000 | 1.000 | 0.1206 | 0.2573 | 0.0670 | 0.990 | 900/900 | 0 (0 ms) |
| cheap-arbiter-raw | 0.1103 (0.1100-0.1106) | 1.0000 | 1.000 | 0.1304 | 0.2743 | 0.0753 | 0.990 | 900/900 | 0 (0 ms) |
| cheap-A-only | 0.3557 (0.3551-0.3564) | 1.0000 | 1.000 | 0.2359 | 0.3367 | 0.2108 | 0.000 | 0/900 | never |

## sun_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0001 (0.0001-0.0001) | 0.4410 | 1.000 | 0.0115 | 0.0134 | 0.0113 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.3526 (0.3520-0.3533) | 1.0000 | 1.000 | 0.2357 | 0.3367 | 0.2105 | 0.054 | 0/900 | never |
| cheap-arbiter-raw | 0.4137 (0.4132-0.4142) | 1.0000 | 1.000 | 0.2616 | 0.3573 | 0.2386 | 0.054 | 0/900 | never |
| cheap-A-only | 0.3557 (0.3551-0.3564) | 1.0000 | 1.000 | 0.2359 | 0.3367 | 0.2108 | 0.000 | 0/900 | never |

## contamination

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.9337 (0.9330-0.9345) | 0.9907 | 0.067 | 0.6087 | 0.6494 | 0.5971 | 0.937 | 900/900 | 2 (67 ms) |
| premium-dual-f0 | 0.0113 (0.0082-0.0148) | 0.0559 | 0.067 | 0.0182 | 0.0188 | 0.0177 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.2416 (0.2412-0.2421) | 1.0000 | 1.000 | 0.2492 | 0.4724 | 0.1753 | 0.996 | 900/900 | 0 (0 ms) |
| cheap-arbiter-raw | 0.2445 (0.2441-0.2448) | 1.0000 | 1.000 | 0.2669 | 0.4882 | 0.1968 | 0.996 | 900/900 | 0 (0 ms) |
| cheap-A-only | 0.9816 (0.9808-0.9824) | 1.0000 | 1.000 | 0.6036 | 0.7089 | 0.5809 | 0.000 | 0/900 | never |

## internal

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.2014 (0.1991-0.2035) | 0.9644 | 0.067 | 0.2039 | 0.4393 | 0.0568 | 0.975 | 900/900 | 2 (67 ms) |
| premium-dual-f0 | 0.0301 (0.0292-0.0310) | 0.7493 | 0.067 | 0.0483 | 0.1161 | 0.0184 | 0.993 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1590 (0.1585-0.1596) | 1.0000 | 1.000 | 0.2117 | 0.4883 | 0.0844 | 0.936 | 900/900 | 1 (33 ms) |
| cheap-arbiter-raw | 0.1621 (0.1616-0.1626) | 1.0000 | 1.000 | 0.2166 | 0.4947 | 0.0916 | 0.936 | 900/900 | 1 (33 ms) |
| cheap-A-only | 0.5560 (0.5545-0.5576) | 1.0000 | 1.000 | 0.6343 | 1.0528 | 0.5146 | 0.000 | 0/900 | never |

## interference

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - |
| premium-dual-f0 | 0.0013 (0.0013-0.0014) | 0.7213 | 1.000 | 0.0129 | 0.0135 | 0.0129 | 0.964 | 900/900 | 0 (0 ms) |
| premium-dual-f50 | 0.0005 (0.0005-0.0006) | 0.7057 | 1.000 | 0.0120 | 0.0129 | 0.0119 | 0.984 | 900/900 | 0 (0 ms) |
| premium-dual-f100 | 0.0001 (0.0001-0.0002) | 0.6905 | 1.000 | 0.0116 | 0.0125 | 0.0114 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.0857 (0.0854-0.0861) | 1.0000 | 1.000 | 0.0459 | 0.0625 | 0.0419 | 0.346 | 899/900 | 4 (133 ms) |
| cheap-arbiter-raw | 0.1061 (0.1058-0.1064) | 1.0000 | 1.000 | 0.0570 | 0.0686 | 0.0544 | 0.346 | 899/900 | 4 (133 ms) |
| cheap-A-only | 0.1110 (0.1104-0.1115) | 1.0000 | 1.000 | 0.0537 | 0.0626 | 0.0518 | 0.000 | 0/900 | never |

## Ratios: cheap-arbiter / premium arms (paired bootstrap 95% CI)

| condition | silent rate / premium-single | silent rate / premium-dual | RMSE / premium-single | RMSE / premium-dual |
|---|---|---|---|---|
| healthy | 738.888 (659.265-834.258) | 154.680 (118.520-212.880) | 1.292 (1.262-1.324) | 1.598 (1.558-1.639) |
| noise_ind | 0.294 (0.292-0.295) | 24.872 (23.384-26.461) | 1.410 (1.398-1.422) | 9.182 (9.082-9.297) |
| noise_ind_rel | 0.479 (0.478-0.481) | 11.897 (11.404-12.459) | 3.251 (3.231-3.272) | 8.725 (8.628-8.830) |
| noise_cm | 1.269 (1.264-1.273) | 3.815 (3.761-3.868) | 2.833 (2.822-2.844) | 8.309 (8.250-8.371) |
| specular_ind | 0.419 (0.416-0.421) | 190.463 (146.495-260.655) | 0.140 (0.138-0.142) | 9.489 (9.243-9.764) |
| specular_cm | 2.159 (2.156-2.163) | 2.736 (2.727-2.746) | 1.402 (1.398-1.405) | 1.633 (1.625-1.642) |
| scatter_ind | 1.400 (1.388-1.413) | 61.690 (57.413-66.401) | 1.255 (1.250-1.260) | 12.084 (11.710-12.481) |
| scatter_cm | 2.004 (1.989-2.018) | 3.120 (3.081-3.159) | 1.437 (1.433-1.442) | 2.570 (2.549-2.591) |
| sun_ind | 2393.612 (2117.560-2733.128) | 942.691 (760.583-1230.591) | 8.222 (8.027-8.426) | 10.483 (10.202-10.800) |
| sun_cm | 9209.078 (8160.303-10506.983) | 4435.389 (3594.430-5726.632) | 16.071 (15.695-16.460) | 20.529 (19.986-21.127) |
| contamination | 0.259 (0.258-0.259) | 21.430 (16.259-29.410) | 0.409 (0.408-0.411) | 13.728 (13.224-14.208) |
| internal | 0.790 (0.781-0.799) | 5.276 (5.123-5.441) | 1.038 (1.034-1.042) | 4.379 (4.270-4.478) |
| interference | 2599.203 (2323.682-2938.757) | 63.666 (60.293-67.199) | 3.155 (3.079-3.228) | 3.544 (3.468-3.624) |

## Silent error rate per seed

| condition | arm | 20263401 | 20263402 | 20263403 |
|---|---|---|---|---|
| healthy | premium-single | 0.0000 | 0.0000 | 0.0000 |
| healthy | premium-dual-f0 | 0.0001 | 0.0002 | 0.0002 |
| healthy | cheap-arbiter | 0.0241 | 0.0252 | 0.0238 |
| noise_ind | premium-single | 0.5405 | 0.5471 | 0.5537 |
| noise_ind | premium-dual-f0 | 0.0068 | 0.0064 | 0.0062 |
| noise_ind | cheap-arbiter | 0.1581 | 0.1637 | 0.1601 |
| noise_ind_rel | premium-single | 0.3335 | 0.3352 | 0.3364 |
| noise_ind_rel | premium-dual-f0 | 0.0133 | 0.0133 | 0.0140 |
| noise_ind_rel | cheap-arbiter | 0.1581 | 0.1637 | 0.1601 |
| noise_cm | premium-single | 0.5405 | 0.5471 | 0.5537 |
| noise_cm | premium-dual-f0 | 0.1765 | 0.1765 | 0.1938 |
| noise_cm | cheap-arbiter | 0.7099 | 0.6808 | 0.6916 |
| specular_ind | premium-single | 0.0868 | 0.0887 | 0.0896 |
| specular_ind | premium-dual-f0 | 0.0002 | 0.0002 | 0.0002 |
| specular_ind | cheap-arbiter | 0.0360 | 0.0380 | 0.0368 |
| specular_cm | premium-single | 0.0868 | 0.0887 | 0.0896 |
| specular_cm | premium-dual-f0 | 0.0688 | 0.0695 | 0.0709 |
| specular_cm | cheap-arbiter | 0.1892 | 0.1936 | 0.1895 |
| scatter_ind | premium-single | 0.0578 | 0.0562 | 0.0571 |
| scatter_ind | premium-dual-f0 | 0.0012 | 0.0013 | 0.0013 |
| scatter_ind | cheap-arbiter | 0.0809 | 0.0810 | 0.0775 |
| scatter_cm | premium-single | 0.0578 | 0.0562 | 0.0571 |
| scatter_cm | premium-dual-f0 | 0.0360 | 0.0362 | 0.0376 |
| scatter_cm | cheap-arbiter | 0.1165 | 0.1147 | 0.1115 |
| sun_ind | premium-single | 0.0000 | 0.0000 | 0.0000 |
| sun_ind | premium-dual-f0 | 0.0001 | 0.0001 | 0.0001 |
| sun_ind | cheap-arbiter | 0.0899 | 0.0938 | 0.0912 |
| sun_cm | premium-single | 0.0000 | 0.0000 | 0.0000 |
| sun_cm | premium-dual-f0 | 0.0001 | 0.0001 | 0.0001 |
| sun_cm | cheap-arbiter | 0.3594 | 0.3479 | 0.3505 |
| contamination | premium-single | 0.9333 | 0.9318 | 0.9361 |
| contamination | premium-dual-f0 | 0.0186 | 0.0112 | 0.0034 |
| contamination | cheap-arbiter | 0.2401 | 0.2466 | 0.2381 |
| internal | premium-single | 0.2024 | 0.1998 | 0.2019 |
| internal | premium-dual-f0 | 0.0296 | 0.0295 | 0.0313 |
| internal | cheap-arbiter | 0.1601 | 0.1600 | 0.1571 |
| interference | premium-single | 0.0000 | 0.0000 | 0.0000 |
| interference | premium-dual-f0 | 0.0013 | 0.0013 | 0.0014 |
| interference | cheap-arbiter | 0.0859 | 0.0848 | 0.0864 |

## False handling on unaffected pixels (withheld or switched share of pixels outside the affected mask)

| arm | healthy | noise_ind | noise_ind_rel | noise_cm | specular_ind | specular_cm | scatter_ind | scatter_cm | sun_ind | sun_cm | contamination | internal | interference |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0255 | nan | nan | nan | 0.0352 | 0.0352 | 0.0227 | 0.0227 | 0.0289 | 0.0289 | 0.7560 | 0.8913 | 0.0255 |
| premium-dual-f0 | 0.1093 | nan | nan | nan | 0.1335 | 0.1357 | 0.0930 | 0.0911 | 0.0821 | 0.1180 | 0.8121 | 0.9016 | 0.2190 |
| cheap-arbiter | 0.0002 | nan | nan | nan | 0.1157 | 0.0002 | 0.1198 | 0.0005 | 0.0002 | 0.0001 | 0.9583 | 0.2767 | 0.1515 |

Arbiter switched region-frames, healthy (frames 15-44): 0.00017

## CNN tiles per frame (frames 15-44)

| arm | healthy | noise_ind | noise_ind_rel | noise_cm | specular_ind | specular_cm | scatter_ind | scatter_cm | sun_ind | sun_cm | contamination | internal | interference |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cheap-arbiter | 23.19 | 30.23 | 30.23 | 47.92 | 26.86 | 33.19 | 23.22 | 22.48 | 26.99 | 34.81 | 30.49 | 22.46 | 34.41 |
| cheap-A-only | 23.20 | 47.98 | 47.98 | 47.98 | 33.19 | 33.19 | 22.48 | 22.48 | 34.87 | 34.87 | 29.70 | 0.00 | 38.00 |

## Check cost per frame (hand counts, FLOPs)

- arbiter_check: 84,480
- reprojection_per_camera: 150,528
- cheap_check_with_reprojection: 385,536
- dual_check: 162,816
- cnn_per_tile_interior: 1,410,048
- premium_internal_diagnostics: not documented

Calibration (frozen procedure on the 30 Hz clock): k_arb 0.8602; tau_d 0.02992 m; static A 0.0006659 m^2
