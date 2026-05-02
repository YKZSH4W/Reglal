from math import *
global contador

def test(x):
    print("debug")
    try:
        return eval(x)
    except:
        return None
