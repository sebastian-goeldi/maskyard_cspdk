#!/bin/bash
PYTHONPATH=../cspdk uv run --no-project --python 3.12 --with 'gdsfactory~=9.51.0' --with gdsfactoryplus==2.4.588 python "$@"
