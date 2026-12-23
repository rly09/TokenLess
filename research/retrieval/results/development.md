9 documents, 37 answerable, 6 unanswerable

## Ranking

| Method | R@1 | R@3 | R@5 | R@10 | R@20 | P@5 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| bm25 | 0.703 | 0.865 | 0.946 [0.87, 1.00] | 1.000 | 1.000 | 0.222 | 0.803 [0.70, 0.90] | 0.819 |
| semantic:bge-small-en-v1.5 | 0.649 | 0.811 | 0.946 [0.87, 1.00] | 1.000 | 1.000 | 0.211 | 0.763 [0.66, 0.86] | 0.805 |
| semantic:all-MiniLM-L6-v2 | 0.595 | 0.730 | 0.757 [0.64, 0.86] | 0.946 | 1.000 | 0.168 | 0.699 [0.61, 0.77] | 0.722 |
| hybrid:bge-small-en-v1.5 | 0.730 | 0.919 | 1.000 [1.00, 1.00] | 1.000 | 1.000 | 0.232 | 0.833 [0.72, 0.94] | 0.853 |
| hybrid:all-MiniLM-L6-v2 | 0.730 | 0.865 | 1.000 [1.00, 1.00] | 1.000 | 1.000 | 0.227 | 0.816 [0.73, 0.90] | 0.833 |

## Context

| Method | Budget | Evidence coverage | Fully covered | Mean prompt tokens | Reduction, mean | Chunk precision | Citations right |
|---|---|---|---|---|---|---|---|
| full text | none | 1.000 [1.00, 1.00] | 1.000 | 18,420 | 0 % | | |
| truncation | 1000 | 0.108 [0.00, 0.22] | 0.108 | 984 | 91.7 % | | |
| truncation | 2000 | 0.162 [0.06, 0.28] | 0.162 | 1,984 | 83.3 % | | |
| truncation | 4000 | 0.432 [0.25, 0.64] | 0.432 | 3,984 | 66.6 % | | |
| bm25 | 1000 | 0.946 [0.83, 1.00] | 0.946 | 916 | 92.3 % | 0.304 | 821/829 |
| bm25 | 2000 | 0.973 [0.92, 1.00] | 0.973 | 1,812 | 85.1 % | 0.172 | 1599/1614 |
| bm25 | 4000 | 1.000 [1.00, 1.00] | 1.000 | 2,848 | 76.9 % | 0.127 | 2718/2746 |
| semantic:bge-small-en-v1.5 | 1000 | 0.838 [0.69, 0.95] | 0.838 | 923 | 92.3 % | 0.266 | 777/780 |
| semantic:bge-small-en-v1.5 | 2000 | 0.946 [0.83, 1.00] | 0.946 | 1,842 | 84.9 % | 0.161 | 1642/1657 |
| semantic:bge-small-en-v1.5 | 4000 | 1.000 [1.00, 1.00] | 1.000 | 2,840 | 77.4 % | 0.124 | 2830/2855 |
| semantic:all-MiniLM-L6-v2 | 1000 | 0.703 [0.61, 0.81] | 0.703 | 917 | 92.3 % | 0.227 | 820/823 |
| semantic:all-MiniLM-L6-v2 | 2000 | 0.865 [0.79, 0.94] | 0.865 | 1,891 | 84.3 % | 0.139 | 1687/1702 |
| semantic:all-MiniLM-L6-v2 | 4000 | 0.973 [0.92, 1.00] | 0.973 | 2,929 | 76.1 % | 0.112 | 2869/2897 |
| hybrid:bge-small-en-v1.5 | 1000 | 0.865 [0.69, 1.00] | 0.865 | 931 | 92.2 % | 0.275 | 822/826 |
| hybrid:bge-small-en-v1.5 | 2000 | 1.000 [1.00, 1.00] | 1.000 | 1,904 | 84.1 % | 0.170 | 1701/1711 |
| hybrid:bge-small-en-v1.5 | 4000 | 1.000 [1.00, 1.00] | 1.000 | 3,066 | 74.5 % | 0.112 | 2873/2904 |
| hybrid:all-MiniLM-L6-v2 | 1000 | 0.838 [0.72, 0.95] | 0.838 | 928 | 92.2 % | 0.256 | 787/797 |
| hybrid:all-MiniLM-L6-v2 | 2000 | 1.000 [1.00, 1.00] | 1.000 | 1,909 | 84.0 % | 0.170 | 1689/1704 |
| hybrid:all-MiniLM-L6-v2 | 4000 | 1.000 [1.00, 1.00] | 1.000 | 3,109 | 73.8 % | 0.109 | 2967/2997 |

## Coverage by question type, budget 2000

| Type | n | bm25 | semantic:bge-small-en-v1.5 | semantic:all-MiniLM-L6-v2 | hybrid:bge-small-en-v1.5 | hybrid:all-MiniLM-L6-v2 |
|---|---|---|---|---|---|---|
| definition | 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| exception | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| fact | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| multi | 1 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| negation | 3 | 1.00 | 1.00 | 0.67 | 1.00 | 1.00 |
| numeric | 12 | 1.00 | 1.00 | 0.83 | 1.00 | 1.00 |
| paraphrase | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| table | 6 | 0.83 | 0.67 | 0.67 | 1.00 | 1.00 |

## Low-confidence signal, budget 2000

| Method | Unanswerable, warned | Answerable, warned |
|---|---|---|
| bm25 | 4/6 | 4/37 |
| semantic:bge-small-en-v1.5 | 6/6 | 5/37 |
| semantic:all-MiniLM-L6-v2 | 6/6 | 6/37 |
| hybrid:bge-small-en-v1.5 | 6/6 | 4/37 |
| hybrid:all-MiniLM-L6-v2 | 6/6 | 4/37 |

## Time

| Method | Rank, median ms | Context at 2000, median ms |
|---|---|---|
| bm25 | 0.1 | 8.7 |
| semantic:bge-small-en-v1.5 | 31.0 | 40.2 |
| semantic:all-MiniLM-L6-v2 | 14.1 | 23.5 |
| hybrid:bge-small-en-v1.5 | 31.1 | 42.7 |
| hybrid:all-MiniLM-L6-v2 | 15.0 | 25.7 |
