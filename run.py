#!/usr/bin/env python
"""项目入口：python run.py [--test] [--hotkey ...]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voice_input.app import main

if __name__ == "__main__":
    main()
