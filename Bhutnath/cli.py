import sys
from Bhutnath.gateway import ask
if __name__ == "__main__":
    print(ask(" ".join(sys.argv[1:]) or "Namaste"))
