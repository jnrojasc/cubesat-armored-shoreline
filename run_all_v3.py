import sys
sys.dont_write_bytecode = True
"""run_all_v3.py — in-process P0..P5 (usage: python run_all_v3.py [first_step] [last_step])."""
import importlib
import config_v3 as C


def main(first=0, last=5):
    with C.v3_lock():
        with C.rtk_guard():
            C.verify_bronze(False)
        for k in range(first, last + 1):
            mod = importlib.import_module(f"step_p{k}")
            C.log(f"==== STEP P{k} ====")
            mod.main()
        C.verify_bronze(True)
        C.assert_no_tif_in_drive()


if __name__ == "__main__":
    a = [int(x) for x in sys.argv[1:]]
    main(*(a + [0, 5][len(a):]))
