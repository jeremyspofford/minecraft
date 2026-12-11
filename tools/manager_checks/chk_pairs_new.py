import sys
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov, itertools
new = ["N_maze","N_tour","N_pandora","N_harbor_fix","N_islands","N_deepatl"]
from chk_pairs import show
for a, b in itertools.permutations(new, 2):
    show(a, b)
print("--- pier_v2 vs harbor_fix piers")
show("N_pier_v2", "N_harbor_fix"); show("N_harbor_fix", "N_pier_v2")
