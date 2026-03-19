#!/bin/bash
# Run this once after pip install -r requirements.txt
# Installs the Chromium browser binary needed by Playwright
pip install playwright
playwright install chromium --with-deps
