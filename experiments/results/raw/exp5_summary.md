| algorithm | n | k | input | median ms | mean ms | stdev ms | counters |
|---|---|---|---|---|---|---|---|
| merge_sort | 10 | 0 | random | 0.022 | 0.026 | 0.009 | {"compare": 25, "write": 40} |
| quick_sort | 10 | 0 | random | 0.075 | 0.084 | 0.021 | {"compare": 35, "partition": 6, "pivot": 6, "swap": 21} |
| heap_sort | 10 | 0 | random | 0.039 | 0.043 | 0.011 | {"compare": 42, "heap_pop": 10, "swap": 19} |
| top_k_sized_heap | 10 | 1 | random | 0.011 | 0.017 | 0.013 | {"compare": 9, "heap_pop": 3, "heap_push": 3} |
| top_k_heapify | 10 | 1 | random | 0.020 | 0.025 | 0.010 | {"compare": 21, "heap_pop": 1, "swap": 8} |
| top_k_sized_heap | 10 | 10 | random | 0.043 | 0.048 | 0.013 | {"compare": 40, "heap_pop": 10, "heap_push": 10, "swap": 18} |
| top_k_heapify | 10 | 10 | random | 0.040 | 0.045 | 0.012 | {"compare": 42, "heap_pop": 10, "swap": 19} |
| top_k_sized_heap | 10 | 5 | random | 0.034 | 0.039 | 0.014 | {"compare": 30, "heap_pop": 8, "heap_push": 8, "swap": 11} |
| top_k_heapify | 10 | 5 | random | 0.033 | 0.037 | 0.010 | {"compare": 36, "heap_pop": 5, "swap": 16} |
| top_k_sized_heap | 10 | 9 | random | 0.045 | 0.050 | 0.012 | {"compare": 43, "heap_pop": 10, "heap_push": 10, "swap": 19} |
| top_k_heapify | 10 | 9 | random | 0.034 | 0.037 | 0.008 | {"compare": 42, "heap_pop": 9, "swap": 19} |
| merge_sort | 10 | 0 | sorted | 0.020 | 0.023 | 0.006 | {"compare": 21, "write": 40} |
| quick_sort | 10 | 0 | sorted | 0.046 | 0.051 | 0.013 | {"compare": 35, "partition": 6, "pivot": 6, "swap": 22} |
| heap_sort | 10 | 0 | sorted | 0.034 | 0.038 | 0.009 | {"compare": 35, "heap_pop": 10, "swap": 12} |
| top_k_sized_heap | 10 | 1 | sorted | 0.007 | 0.011 | 0.009 | {"compare": 9, "heap_pop": 1, "heap_push": 1} |
| top_k_heapify | 10 | 1 | sorted | 0.016 | 0.020 | 0.009 | {"compare": 15, "heap_pop": 1, "swap": 3} |
| top_k_sized_heap | 10 | 10 | sorted | 0.046 | 0.051 | 0.011 | {"compare": 43, "heap_pop": 10, "heap_push": 10, "swap": 29} |
| top_k_heapify | 10 | 10 | sorted | 0.035 | 0.039 | 0.009 | {"compare": 35, "heap_pop": 10, "swap": 12} |
| top_k_sized_heap | 10 | 5 | sorted | 0.021 | 0.027 | 0.014 | {"compare": 17, "heap_pop": 5, "heap_push": 5, "swap": 8} |
| top_k_heapify | 10 | 5 | sorted | 0.029 | 0.033 | 0.009 | {"compare": 29, "heap_pop": 5, "swap": 9} |
| top_k_sized_heap | 10 | 9 | sorted | 0.040 | 0.044 | 0.012 | {"compare": 37, "heap_pop": 9, "heap_push": 9, "swap": 24} |
| top_k_heapify | 10 | 9 | sorted | 0.032 | 0.038 | 0.010 | {"compare": 35, "heap_pop": 9, "swap": 12} |
| merge_sort | 10 | 0 | reverse | 0.015 | 0.017 | 0.005 | {"compare": 15, "write": 40} |
| quick_sort | 10 | 0 | reverse | 0.045 | 0.051 | 0.014 | {"compare": 36, "partition": 6, "pivot": 6, "swap": 19} |
| heap_sort | 10 | 0 | reverse | 0.041 | 0.045 | 0.011 | {"compare": 41, "heap_pop": 10, "swap": 21} |
| top_k_sized_heap | 10 | 1 | reverse | 0.018 | 0.022 | 0.010 | {"compare": 9, "heap_pop": 10, "heap_push": 10} |
| top_k_heapify | 10 | 1 | reverse | 0.021 | 0.024 | 0.007 | {"compare": 20, "heap_pop": 1, "swap": 11} |
| top_k_sized_heap | 10 | 10 | reverse | 0.043 | 0.056 | 0.027 | {"compare": 35, "heap_pop": 10, "heap_push": 10, "swap": 12} |
| top_k_heapify | 10 | 10 | reverse | 0.034 | 0.037 | 0.009 | {"compare": 41, "heap_pop": 10, "swap": 21} |
| top_k_sized_heap | 10 | 5 | reverse | 0.035 | 0.040 | 0.012 | {"compare": 33, "heap_pop": 10, "heap_push": 10, "swap": 11} |
| top_k_heapify | 10 | 5 | reverse | 0.032 | 0.036 | 0.009 | {"compare": 35, "heap_pop": 5, "swap": 18} |
| top_k_sized_heap | 10 | 9 | reverse | 0.042 | 0.046 | 0.010 | {"compare": 35, "heap_pop": 10, "heap_push": 10, "swap": 13} |
| top_k_heapify | 10 | 9 | reverse | 0.039 | 0.044 | 0.013 | {"compare": 41, "heap_pop": 9, "swap": 21} |
| merge_sort | 10 | 0 | duplicates | 0.024 | 0.027 | 0.008 | {"compare": 26, "write": 40} |
| quick_sort | 10 | 0 | duplicates | 0.048 | 0.055 | 0.018 | {"compare": 39, "partition": 6, "pivot": 6, "swap": 23} |
| heap_sort | 10 | 0 | duplicates | 0.039 | 0.043 | 0.009 | {"compare": 41, "heap_pop": 10, "swap": 17} |
| top_k_sized_heap | 10 | 1 | duplicates | 0.011 | 0.015 | 0.009 | {"compare": 9, "heap_pop": 3, "heap_push": 3} |
| top_k_heapify | 10 | 1 | duplicates | 0.021 | 0.024 | 0.008 | {"compare": 21, "heap_pop": 1, "swap": 8} |
| top_k_sized_heap | 10 | 10 | duplicates | 0.045 | 0.049 | 0.012 | {"compare": 40, "heap_pop": 10, "heap_push": 10, "swap": 20} |
| top_k_heapify | 10 | 10 | duplicates | 0.040 | 0.045 | 0.010 | {"compare": 41, "heap_pop": 10, "swap": 17} |
| top_k_sized_heap | 10 | 5 | duplicates | 0.038 | 0.043 | 0.011 | {"compare": 34, "heap_pop": 9, "heap_push": 9, "swap": 14} |
| top_k_heapify | 10 | 5 | duplicates | 0.032 | 0.035 | 0.008 | {"compare": 35, "heap_pop": 5, "swap": 14} |
| top_k_sized_heap | 10 | 9 | duplicates | 0.048 | 0.054 | 0.012 | {"compare": 42, "heap_pop": 10, "heap_push": 10, "swap": 21} |
| top_k_heapify | 10 | 9 | duplicates | 0.041 | 0.044 | 0.010 | {"compare": 41, "heap_pop": 9, "swap": 17} |
| merge_sort | 100 | 0 | random | 0.319 | 0.316 | 0.021 | {"compare": 573, "write": 700} |
| quick_sort | 100 | 0 | random | 0.481 | 0.485 | 0.032 | {"compare": 716, "partition": 62, "pivot": 62, "swap": 571} |
| heap_sort | 100 | 0 | random | 0.726 | 0.723 | 0.069 | {"compare": 1034, "heap_pop": 100, "swap": 482} |
| top_k_sized_heap | 100 | 1 | random | 0.062 | 0.066 | 0.010 | {"compare": 99, "heap_pop": 6, "heap_push": 6} |
| top_k_heapify | 100 | 1 | random | 0.159 | 0.159 | 0.011 | {"compare": 197, "heap_pop": 1, "swap": 83} |
| top_k_sized_heap | 100 | 10 | random | 0.216 | 0.221 | 0.013 | {"compare": 324, "heap_pop": 41, "heap_push": 41, "swap": 118} |
| top_k_heapify | 100 | 10 | random | 0.225 | 0.231 | 0.018 | {"compare": 298, "heap_pop": 10, "swap": 131} |
| top_k_sized_heap | 100 | 50 | random | 0.586 | 0.589 | 0.027 | {"compare": 856, "heap_pop": 86, "heap_push": 86, "swap": 382} |
| top_k_heapify | 100 | 50 | random | 0.466 | 0.464 | 0.025 | {"compare": 697, "heap_pop": 50, "swap": 320} |
| top_k_sized_heap | 100 | 99 | random | 0.783 | 0.787 | 0.049 | {"compare": 1048, "heap_pop": 100, "heap_push": 100, "swap": 511} |
| top_k_heapify | 100 | 99 | random | 0.635 | 0.652 | 0.040 | {"compare": 1034, "heap_pop": 99, "swap": 482} |
| merge_sort | 100 | 0 | sorted | 0.247 | 0.250 | 0.011 | {"compare": 372, "write": 700} |
| quick_sort | 100 | 0 | sorted | 0.490 | 0.492 | 0.038 | {"compare": 691, "partition": 62, "pivot": 62, "swap": 540} |
| heap_sort | 100 | 0 | sorted | 0.678 | 0.657 | 0.036 | {"compare": 944, "heap_pop": 100, "swap": 417} |
| top_k_sized_heap | 100 | 1 | sorted | 0.059 | 0.061 | 0.008 | {"compare": 99, "heap_pop": 1, "heap_push": 1} |
| top_k_heapify | 100 | 1 | sorted | 0.101 | 0.106 | 0.011 | {"compare": 111, "heap_pop": 1, "swap": 6} |
| top_k_sized_heap | 100 | 10 | sorted | 0.092 | 0.096 | 0.010 | {"compare": 133, "heap_pop": 10, "heap_push": 10, "swap": 29} |
| top_k_heapify | 100 | 10 | sorted | 0.173 | 0.173 | 0.010 | {"compare": 215, "heap_pop": 10, "swap": 58} |
| top_k_sized_heap | 100 | 50 | sorted | 0.396 | 0.404 | 0.027 | {"compare": 555, "heap_pop": 50, "heap_push": 50, "swap": 337} |
| top_k_heapify | 100 | 50 | sorted | 0.385 | 0.416 | 0.083 | {"compare": 618, "heap_pop": 50, "swap": 255} |
| top_k_sized_heap | 100 | 99 | sorted | 0.893 | 0.904 | 0.064 | {"compare": 1276, "heap_pop": 99, "heap_push": 99, "swap": 850} |
| top_k_heapify | 100 | 99 | sorted | 0.562 | 0.581 | 0.035 | {"compare": 944, "heap_pop": 99, "swap": 417} |
| merge_sort | 100 | 0 | reverse | 0.233 | 0.237 | 0.013 | {"compare": 316, "write": 700} |
| quick_sort | 100 | 0 | reverse | 0.485 | 0.496 | 0.034 | {"compare": 712, "partition": 63, "pivot": 63, "swap": 552} |
| heap_sort | 100 | 0 | reverse | 0.680 | 0.697 | 0.052 | {"compare": 1081, "heap_pop": 100, "swap": 541} |
| top_k_sized_heap | 100 | 1 | reverse | 0.152 | 0.156 | 0.012 | {"compare": 99, "heap_pop": 100, "heap_push": 100} |
| top_k_heapify | 100 | 1 | reverse | 0.158 | 0.162 | 0.011 | {"compare": 202, "heap_pop": 1, "swap": 101} |
| top_k_sized_heap | 100 | 10 | reverse | 0.530 | 0.518 | 0.045 | {"compare": 660, "heap_pop": 100, "heap_push": 100, "swap": 234} |
| top_k_heapify | 100 | 10 | reverse | 0.225 | 0.227 | 0.014 | {"compare": 302, "heap_pop": 10, "swap": 151} |
| top_k_sized_heap | 100 | 50 | reverse | 0.704 | 0.690 | 0.043 | {"compare": 953, "heap_pop": 100, "heap_push": 100, "swap": 394} |
| top_k_heapify | 100 | 50 | reverse | 0.483 | 0.483 | 0.035 | {"compare": 737, "heap_pop": 50, "swap": 367} |
| top_k_sized_heap | 100 | 99 | reverse | 0.655 | 0.660 | 0.041 | {"compare": 945, "heap_pop": 100, "heap_push": 100, "swap": 416} |
| top_k_heapify | 100 | 99 | reverse | 0.678 | 0.670 | 0.026 | {"compare": 1081, "heap_pop": 99, "swap": 541} |
| merge_sort | 100 | 0 | duplicates | 0.391 | 0.402 | 0.028 | {"compare": 555, "write": 700} |
| quick_sort | 100 | 0 | duplicates | 0.562 | 0.574 | 0.035 | {"compare": 687, "partition": 64, "pivot": 64, "swap": 546} |
| heap_sort | 100 | 0 | duplicates | 0.817 | 0.821 | 0.065 | {"compare": 1026, "heap_pop": 100, "swap": 483} |
| top_k_sized_heap | 100 | 1 | duplicates | 0.065 | 0.069 | 0.011 | {"compare": 99, "heap_pop": 4, "heap_push": 4} |
| top_k_heapify | 100 | 1 | duplicates | 0.167 | 0.175 | 0.014 | {"compare": 190, "heap_pop": 1, "swap": 76} |
| top_k_sized_heap | 100 | 10 | duplicates | 0.247 | 0.247 | 0.016 | {"compare": 269, "heap_pop": 33, "heap_push": 33, "swap": 88} |
| top_k_heapify | 100 | 10 | duplicates | 0.224 | 0.260 | 0.069 | {"compare": 290, "heap_pop": 10, "swap": 123} |
| top_k_sized_heap | 100 | 50 | duplicates | 0.653 | 0.671 | 0.048 | {"compare": 804, "heap_pop": 81, "heap_push": 81, "swap": 357} |
| top_k_heapify | 100 | 50 | duplicates | 0.513 | 0.539 | 0.067 | {"compare": 696, "heap_pop": 50, "swap": 323} |
| top_k_sized_heap | 100 | 99 | duplicates | 0.832 | 0.854 | 0.045 | {"compare": 1042, "heap_pop": 100, "heap_push": 100, "swap": 508} |
| top_k_heapify | 100 | 99 | duplicates | 0.865 | 0.858 | 0.089 | {"compare": 1026, "heap_pop": 99, "swap": 483} |
| merge_sort | 1000 | 0 | random | 4.157 | 4.143 | 0.187 | {"compare": 8738, "write": 10000} |
| quick_sort | 1000 | 0 | random | 6.735 | 6.548 | 0.284 | {"compare": 11501, "partition": 633, "pivot": 633, "swap": 10020} |
| heap_sort | 1000 | 0 | random | 9.640 | 9.836 | 0.627 | {"compare": 16873, "heap_pop": 1000, "swap": 8117} |
| top_k_sized_heap | 1000 | 1 | random | 0.533 | 0.543 | 0.021 | {"compare": 999, "heap_pop": 9, "heap_push": 9} |
| top_k_heapify | 1000 | 1 | random | 1.371 | 1.403 | 0.111 | {"compare": 1897, "heap_pop": 1, "swap": 769} |
| top_k_sized_heap | 1000 | 10 | random | 0.811 | 0.857 | 0.097 | {"compare": 1384, "heap_pop": 67, "heap_push": 67, "swap": 197} |
| top_k_heapify | 1000 | 10 | random | 1.552 | 1.748 | 0.340 | {"compare": 2057, "heap_pop": 10, "swap": 847} |
| top_k_sized_heap | 1000 | 500 | random | 8.372 | 8.588 | 0.440 | {"compare": 14061, "heap_pop": 853, "heap_push": 853, "swap": 6552} |
| top_k_heapify | 1000 | 500 | random | 5.851 | 6.171 | 0.548 | {"compare": 10349, "heap_pop": 500, "swap": 4915} |
| top_k_sized_heap | 1000 | 999 | random | 10.859 | 11.142 | 0.519 | {"compare": 17171, "heap_pop": 1000, "heap_push": 1000, "swap": 8518} |
| top_k_heapify | 1000 | 999 | random | 9.565 | 9.627 | 0.208 | {"compare": 16873, "heap_pop": 999, "swap": 8117} |
| merge_sort | 1000 | 0 | sorted | 2.844 | 2.948 | 0.174 | {"compare": 5052, "write": 10000} |
| quick_sort | 1000 | 0 | sorted | 6.018 | 6.351 | 0.620 | {"compare": 10982, "partition": 618, "pivot": 618, "swap": 9544} |
| heap_sort | 1000 | 0 | sorted | 8.974 | 9.243 | 0.594 | {"compare": 15965, "heap_pop": 1000, "swap": 7317} |
| top_k_sized_heap | 1000 | 1 | sorted | 0.524 | 0.523 | 0.038 | {"compare": 999, "heap_pop": 1, "heap_push": 1} |
| top_k_heapify | 1000 | 1 | sorted | 0.812 | 0.851 | 0.062 | {"compare": 1017, "heap_pop": 1, "swap": 9} |
| top_k_sized_heap | 1000 | 10 | sorted | 0.586 | 0.609 | 0.051 | {"compare": 1033, "heap_pop": 10, "heap_push": 10, "swap": 29} |
| top_k_heapify | 1000 | 10 | sorted | 0.965 | 0.972 | 0.048 | {"compare": 1179, "heap_pop": 10, "swap": 90} |
| top_k_sized_heap | 1000 | 500 | sorted | 6.277 | 6.345 | 0.203 | {"compare": 10245, "heap_pop": 500, "heap_push": 500, "swap": 6497} |
| top_k_heapify | 1000 | 500 | sorted | 5.433 | 5.489 | 0.253 | {"compare": 9414, "heap_pop": 500, "swap": 4121} |
| top_k_sized_heap | 1000 | 999 | sorted | 14.018 | 14.137 | 0.319 | {"compare": 22438, "heap_pop": 999, "heap_push": 999, "swap": 14958} |
| top_k_heapify | 1000 | 999 | sorted | 9.085 | 9.449 | 1.059 | {"compare": 15965, "heap_pop": 999, "swap": 7317} |
| merge_sort | 1000 | 0 | reverse | 2.905 | 2.902 | 0.089 | {"compare": 4932, "write": 10000} |
| quick_sort | 1000 | 0 | reverse | 6.547 | 6.679 | 0.335 | {"compare": 11798, "partition": 632, "pivot": 632, "swap": 10300} |
| heap_sort | 1000 | 0 | reverse | 9.806 | 10.076 | 0.631 | {"compare": 17583, "heap_pop": 1000, "swap": 8709} |
| top_k_sized_heap | 1000 | 1 | reverse | 1.398 | 1.425 | 0.077 | {"compare": 999, "heap_pop": 1000, "heap_push": 1000} |
| top_k_heapify | 1000 | 1 | reverse | 1.395 | 1.408 | 0.062 | {"compare": 2000, "heap_pop": 1, "swap": 1001} |
| top_k_sized_heap | 1000 | 10 | reverse | 4.778 | 5.056 | 0.543 | {"compare": 6903, "heap_pop": 1000, "heap_push": 1000, "swap": 2458} |
| top_k_heapify | 1000 | 10 | reverse | 1.485 | 1.527 | 0.123 | {"compare": 2158, "heap_pop": 10, "swap": 1080} |
| top_k_sized_heap | 1000 | 500 | reverse | 10.022 | 10.044 | 0.175 | {"compare": 15971, "heap_pop": 1000, "heap_push": 1000, "swap": 7153} |
| top_k_heapify | 1000 | 500 | reverse | 6.224 | 6.269 | 0.323 | {"compare": 10833, "heap_pop": 500, "swap": 5364} |
| top_k_sized_heap | 1000 | 999 | reverse | 9.868 | 9.977 | 0.364 | {"compare": 15966, "heap_pop": 1000, "heap_push": 1000, "swap": 7318} |
| top_k_heapify | 1000 | 999 | reverse | 10.194 | 10.364 | 0.534 | {"compare": 17583, "heap_pop": 999, "swap": 8709} |
| merge_sort | 1000 | 0 | duplicates | 6.098 | 6.174 | 0.314 | {"compare": 8681, "write": 10000} |
| quick_sort | 1000 | 0 | duplicates | 8.864 | 9.006 | 0.325 | {"compare": 10989, "partition": 619, "pivot": 619, "swap": 9553} |
| heap_sort | 1000 | 0 | duplicates | 12.525 | 14.402 | 3.691 | {"compare": 16829, "heap_pop": 1000, "swap": 8068} |
| top_k_sized_heap | 1000 | 1 | duplicates | 0.576 | 0.595 | 0.049 | {"compare": 999, "heap_pop": 4, "heap_push": 4} |
| top_k_heapify | 1000 | 1 | duplicates | 1.522 | 1.543 | 0.115 | {"compare": 1898, "heap_pop": 1, "swap": 756} |
| top_k_sized_heap | 1000 | 10 | duplicates | 0.929 | 0.947 | 0.075 | {"compare": 1283, "heap_pop": 51, "heap_push": 51, "swap": 148} |
| top_k_heapify | 1000 | 10 | duplicates | 1.656 | 1.678 | 0.065 | {"compare": 2058, "heap_pop": 10, "swap": 833} |
| top_k_sized_heap | 1000 | 500 | duplicates | 10.527 | 10.597 | 0.205 | {"compare": 14205, "heap_pop": 857, "heap_push": 857, "swap": 6658} |
| top_k_heapify | 1000 | 500 | duplicates | 6.942 | 7.096 | 0.300 | {"compare": 10313, "heap_pop": 500, "swap": 4879} |
| top_k_sized_heap | 1000 | 999 | duplicates | 12.961 | 12.996 | 0.276 | {"compare": 17295, "heap_pop": 1000, "heap_push": 1000, "swap": 8681} |
| top_k_heapify | 1000 | 999 | duplicates | 11.866 | 12.029 | 0.642 | {"compare": 16829, "heap_pop": 999, "swap": 8068} |
| merge_sort | 10000 | 0 | random | 55.345 | 55.480 | 0.672 | {"compare": 123731, "write": 140000} |
| quick_sort | 10000 | 0 | random | 81.753 | 82.719 | 2.298 | {"compare": 147745, "partition": 6332, "pivot": 6332, "swap": 133289} |
| heap_sort | 10000 | 0 | random | 135.070 | 135.211 | 1.651 | {"compare": 235550, "heap_pop": 10000, "swap": 114308} |
| top_k_sized_heap | 10000 | 1 | random | 4.328 | 4.371 | 0.179 | {"compare": 9999, "heap_pop": 10, "heap_push": 10} |
| top_k_heapify | 10000 | 1 | random | 13.108 | 13.212 | 0.262 | {"compare": 18869, "heap_pop": 1, "swap": 7488} |
| top_k_sized_heap | 10000 | 10 | random | 4.877 | 4.961 | 0.148 | {"compare": 10554, "heap_pop": 94, "heap_push": 94, "swap": 281} |
| top_k_heapify | 10000 | 10 | random | 12.936 | 12.990 | 0.225 | {"compare": 19091, "heap_pop": 10, "swap": 7597} |
| top_k_sized_heap | 10000 | 5000 | random | 121.408 | 124.399 | 8.539 | {"compare": 195703, "heap_pop": 8480, "heap_push": 8480, "swap": 92301} |
| top_k_heapify | 10000 | 5000 | random | 80.406 | 80.757 | 2.298 | {"compare": 137253, "heap_pop": 5000, "swap": 65839} |
| top_k_sized_heap | 10000 | 9999 | random | 149.546 | 150.141 | 3.565 | {"compare": 239179, "heap_pop": 10000, "heap_push": 10000, "swap": 119365} |
| top_k_heapify | 10000 | 9999 | random | 142.602 | 141.384 | 4.049 | {"compare": 235550, "heap_pop": 9999, "swap": 114308} |
| merge_sort | 10000 | 0 | sorted | 43.320 | 44.011 | 1.501 | {"compare": 71712, "write": 140000} |
| quick_sort | 10000 | 0 | sorted | 83.504 | 84.230 | 2.170 | {"compare": 148788, "partition": 6315, "pivot": 6315, "swap": 134110} |
| heap_sort | 10000 | 0 | sorted | 130.813 | 131.449 | 3.164 | {"compare": 226682, "heap_pop": 10000, "swap": 106697} |
| top_k_sized_heap | 10000 | 1 | sorted | 4.540 | 4.688 | 0.302 | {"compare": 9999, "heap_pop": 1, "heap_push": 1} |
| top_k_heapify | 10000 | 1 | sorted | 7.886 | 7.890 | 0.176 | {"compare": 10025, "heap_pop": 1, "swap": 13} |
| top_k_sized_heap | 10000 | 10 | sorted | 4.690 | 4.700 | 0.071 | {"compare": 10033, "heap_pop": 10, "heap_push": 10, "swap": 29} |
| top_k_heapify | 10000 | 10 | sorted | 8.154 | 8.483 | 1.069 | {"compare": 10247, "heap_pop": 10, "swap": 124} |
| top_k_sized_heap | 10000 | 5000 | sorted | 99.901 | 101.514 | 3.250 | {"compare": 152967, "heap_pop": 5000, "heap_push": 5000, "swap": 98645} |
| top_k_heapify | 10000 | 5000 | sorted | 75.976 | 76.470 | 4.036 | {"compare": 128074, "heap_pop": 5000, "swap": 58066} |
| top_k_sized_heap | 10000 | 9999 | sorted | 213.155 | 213.762 | 3.921 | {"compare": 325858, "heap_pop": 9999, "heap_push": 9999, "swap": 217238} |
| top_k_heapify | 10000 | 9999 | sorted | 127.690 | 127.966 | 2.205 | {"compare": 226682, "heap_pop": 9999, "swap": 106697} |
| merge_sort | 10000 | 0 | reverse | 38.967 | 39.336 | 1.131 | {"compare": 64608, "write": 140000} |
| quick_sort | 10000 | 0 | reverse | 84.267 | 84.705 | 3.793 | {"compare": 147646, "partition": 6337, "pivot": 6337, "swap": 132896} |
| heap_sort | 10000 | 0 | reverse | 136.632 | 137.823 | 2.512 | {"compare": 244460, "heap_pop": 10000, "swap": 121957} |
| top_k_sized_heap | 10000 | 1 | reverse | 14.688 | 14.642 | 0.404 | {"compare": 9999, "heap_pop": 10000, "heap_push": 10000} |
| top_k_heapify | 10000 | 1 | reverse | 15.502 | 15.837 | 1.540 | {"compare": 20008, "heap_pop": 1, "swap": 10005} |
| top_k_sized_heap | 10000 | 10 | reverse | 53.103 | 53.042 | 0.444 | {"compare": 69341, "heap_pop": 10000, "heap_push": 10000, "swap": 24676} |
| top_k_heapify | 10000 | 10 | reverse | 14.807 | 14.940 | 0.366 | {"compare": 20236, "heap_pop": 10, "swap": 10119} |
| top_k_sized_heap | 10000 | 5000 | reverse | 142.762 | 142.120 | 2.553 | {"compare": 226444, "heap_pop": 10000, "heap_push": 10000, "swap": 104843} |
| top_k_heapify | 10000 | 5000 | reverse | 80.543 | 80.721 | 1.532 | {"compare": 142352, "heap_pop": 5000, "swap": 70992} |
| top_k_sized_heap | 10000 | 9999 | reverse | 140.633 | 143.140 | 4.378 | {"compare": 226683, "heap_pop": 10000, "heap_push": 10000, "swap": 106698} |
| top_k_heapify | 10000 | 9999 | reverse | 142.246 | 145.401 | 10.351 | {"compare": 244460, "heap_pop": 9999, "swap": 121957} |
| merge_sort | 10000 | 0 | duplicates | 85.964 | 87.303 | 4.808 | {"compare": 123551, "write": 140000} |
| quick_sort | 10000 | 0 | duplicates | 126.558 | 126.496 | 2.973 | {"compare": 153620, "partition": 6346, "pivot": 6346, "swap": 139147} |
| heap_sort | 10000 | 0 | duplicates | 170.325 | 172.774 | 5.996 | {"compare": 235240, "heap_pop": 10000, "swap": 114094} |
| top_k_sized_heap | 10000 | 1 | duplicates | 5.215 | 5.261 | 0.132 | {"compare": 9999, "heap_pop": 4, "heap_push": 4} |
| top_k_heapify | 10000 | 1 | duplicates | 14.386 | 14.829 | 1.078 | {"compare": 18723, "heap_pop": 1, "swap": 7377} |
| top_k_sized_heap | 10000 | 10 | duplicates | 5.534 | 5.688 | 0.560 | {"compare": 10283, "heap_pop": 51, "heap_push": 51, "swap": 148} |
| top_k_heapify | 10000 | 10 | duplicates | 14.599 | 14.529 | 0.343 | {"compare": 18947, "heap_pop": 10, "swap": 7485} |
| top_k_sized_heap | 10000 | 5000 | duplicates | 149.804 | 150.504 | 2.131 | {"compare": 195344, "heap_pop": 8435, "heap_push": 8435, "swap": 92640} |
| top_k_heapify | 10000 | 5000 | duplicates | 95.679 | 96.172 | 2.574 | {"compare": 136935, "heap_pop": 5000, "swap": 65653} |
| top_k_sized_heap | 10000 | 9999 | duplicates | 188.848 | 188.756 | 2.569 | {"compare": 240191, "heap_pop": 10000, "heap_push": 10000, "swap": 120469} |
| top_k_heapify | 10000 | 9999 | duplicates | 166.636 | 171.210 | 10.340 | {"compare": 235240, "heap_pop": 9999, "swap": 114094} |
| merge_sort | 100000 | 0 | random | 815.579 | 814.194 | 17.458 | {"compare": 1566389, "write": 1700000} |
| quick_sort | 100000 | 0 | random | 1147.867 | 1146.240 | 25.640 | {"compare": 1919529, "partition": 63365, "pivot": 63365, "swap": 1774982} |
| heap_sort | 100000 | 0 | random | 1912.090 | 1916.283 | 16.576 | {"compare": 3019536, "heap_pop": 100000, "swap": 1475039} |
| top_k_sized_heap | 100000 | 1 | random | 46.210 | 46.470 | 1.270 | {"compare": 99999, "heap_pop": 12, "heap_push": 12} |
| top_k_heapify | 100000 | 1 | random | 151.241 | 152.356 | 2.965 | {"compare": 188046, "heap_pop": 1, "swap": 74397} |
| top_k_sized_heap | 100000 | 10 | random | 46.600 | 47.119 | 1.491 | {"compare": 100715, "heap_pop": 122, "heap_push": 122, "swap": 352} |
| top_k_heapify | 100000 | 10 | random | 145.343 | 147.875 | 10.076 | {"compare": 188334, "heap_pop": 10, "swap": 74541} |
| top_k_sized_heap | 100000 | 50000 | random | 1685.206 | 1720.773 | 63.430 | {"compare": 2508374, "heap_pop": 84708, "heap_push": 84708, "swap": 1196447} |
| top_k_heapify | 100000 | 50000 | random | 1067.571 | 1072.996 | 24.907 | {"compare": 1704099, "heap_pop": 50000, "swap": 824092} |
| top_k_sized_heap | 100000 | 99999 | random | 2075.943 | 2086.323 | 47.858 | {"compare": 3059735, "heap_pop": 100000, "heap_push": 100000, "swap": 1528738} |
| top_k_heapify | 100000 | 99999 | random | 1953.863 | 1945.091 | 39.857 | {"compare": 3019536, "heap_pop": 99999, "swap": 1475039} |
| merge_sort | 100000 | 0 | sorted | 619.990 | 623.381 | 11.513 | {"compare": 877968, "write": 1700000} |
| quick_sort | 100000 | 0 | sorted | 1187.374 | 1189.013 | 46.744 | {"compare": 1908900, "partition": 63247, "pivot": 63247, "swap": 1761844} |
| heap_sort | 100000 | 0 | sorted | 1749.936 | 1759.102 | 38.861 | {"compare": 2926640, "heap_pop": 100000, "swap": 1397435} |
| top_k_sized_heap | 100000 | 1 | sorted | 54.735 | 61.153 | 16.762 | {"compare": 99999, "heap_pop": 1, "heap_push": 1} |
| top_k_heapify | 100000 | 1 | sorted | 106.407 | 107.297 | 7.611 | {"compare": 100031, "heap_pop": 1, "swap": 16} |
| top_k_sized_heap | 100000 | 10 | sorted | 53.222 | 53.261 | 4.548 | {"compare": 100033, "heap_pop": 10, "heap_push": 10, "swap": 29} |
| top_k_heapify | 100000 | 10 | sorted | 102.078 | 102.077 | 3.184 | {"compare": 100315, "heap_pop": 10, "swap": 158} |
| top_k_sized_heap | 100000 | 50000 | sorted | 1367.962 | 1373.085 | 19.298 | {"compare": 2028444, "heap_pop": 50000, "heap_push": 50000, "swap": 1318963} |
| top_k_heapify | 100000 | 50000 | sorted | 953.382 | 955.668 | 8.705 | {"compare": 1609819, "heap_pop": 50000, "swap": 746778} |
| top_k_sized_heap | 100000 | 99999 | sorted | 2865.846 | 2889.522 | 46.615 | {"compare": 4256794, "heap_pop": 99999, "heap_push": 99999, "swap": 2837862} |
| top_k_heapify | 100000 | 99999 | sorted | 1738.651 | 1738.014 | 19.681 | {"compare": 2926640, "heap_pop": 99999, "swap": 1397435} |
| merge_sort | 100000 | 0 | reverse | 614.776 | 614.133 | 25.595 | {"compare": 815024, "write": 1700000} |
| quick_sort | 100000 | 0 | reverse | 1135.889 | 1141.908 | 32.418 | {"compare": 1902839, "partition": 63229, "pivot": 63229, "swap": 1755740} |
| heap_sort | 100000 | 0 | reverse | 1797.230 | 1797.565 | 5.797 | {"compare": 3112517, "heap_pop": 100000, "swap": 1550855} |
| top_k_sized_heap | 100000 | 1 | reverse | 164.790 | 165.220 | 6.144 | {"compare": 99999, "heap_pop": 100000, "heap_push": 100000} |
| top_k_heapify | 100000 | 1 | reverse | 185.263 | 185.439 | 7.190 | {"compare": 200010, "heap_pop": 1, "swap": 100006} |
| top_k_sized_heap | 100000 | 10 | reverse | 590.331 | 584.208 | 9.200 | {"compare": 693715, "heap_pop": 100000, "heap_push": 100000, "swap": 246864} |
| top_k_heapify | 100000 | 10 | reverse | 185.546 | 184.946 | 3.227 | {"compare": 200296, "heap_pop": 10, "swap": 100148} |
| top_k_sized_heap | 100000 | 50000 | reverse | 1876.389 | 1894.215 | 32.961 | {"compare": 2930828, "heap_pop": 100000, "heap_push": 100000, "swap": 1382021} |
| top_k_heapify | 100000 | 50000 | reverse | 1033.081 | 1027.900 | 15.179 | {"compare": 1756410, "heap_pop": 50000, "swap": 877803} |
| top_k_sized_heap | 100000 | 99999 | reverse | 1856.073 | 1850.185 | 23.731 | {"compare": 2926641, "heap_pop": 100000, "heap_push": 100000, "swap": 1397436} |
| top_k_heapify | 100000 | 99999 | reverse | 1766.794 | 1769.023 | 18.879 | {"compare": 3112517, "heap_pop": 99999, "swap": 1550855} |
| merge_sort | 100000 | 0 | duplicates | 1081.089 | 1080.230 | 10.123 | {"compare": 1562104, "write": 1700000} |
| quick_sort | 100000 | 0 | duplicates | 1554.248 | 1553.262 | 6.884 | {"compare": 1938079, "partition": 63272, "pivot": 63272, "swap": 1793831} |
| heap_sort | 100000 | 0 | duplicates | 2245.778 | 2263.089 | 32.191 | {"compare": 3018681, "heap_pop": 100000, "swap": 1474142} |
| top_k_sized_heap | 100000 | 1 | duplicates | 50.801 | 50.918 | 0.657 | {"compare": 99999, "heap_pop": 4, "heap_push": 4} |
| top_k_heapify | 100000 | 1 | duplicates | 157.013 | 158.147 | 4.265 | {"compare": 187226, "heap_pop": 1, "swap": 73639} |
| top_k_sized_heap | 100000 | 10 | duplicates | 50.994 | 51.316 | 0.807 | {"compare": 100283, "heap_pop": 51, "heap_push": 51, "swap": 148} |
| top_k_heapify | 100000 | 10 | duplicates | 155.141 | 157.350 | 5.338 | {"compare": 187508, "heap_pop": 10, "swap": 73777} |
| top_k_sized_heap | 100000 | 50000 | duplicates | 2012.103 | 2009.553 | 11.768 | {"compare": 2501741, "heap_pop": 84286, "heap_push": 84286, "swap": 1197402} |
| top_k_heapify | 100000 | 50000 | duplicates | 1242.081 | 1243.499 | 12.047 | {"compare": 1703283, "heap_pop": 50000, "swap": 823418} |
| top_k_sized_heap | 100000 | 99999 | duplicates | 2487.803 | 2478.092 | 23.204 | {"compare": 3071419, "heap_pop": 100000, "heap_push": 100000, "swap": 1541641} |
| top_k_heapify | 100000 | 99999 | duplicates | 2264.246 | 2269.336 | 26.443 | {"compare": 3018681, "heap_pop": 99999, "swap": 1474142} |
