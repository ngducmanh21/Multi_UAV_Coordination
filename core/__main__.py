"""Keep python -m core as the stable entry point."""
from .application.cli import main

if __name__ == "__main__":
    main()
