"""Fail explicitly until the SiliconAgent CLI is available."""

import sys

if __name__ == "__main__":
    print("The SiliconAgent CLI is not implemented yet.", file=sys.stderr)
    sys.exit(2)
