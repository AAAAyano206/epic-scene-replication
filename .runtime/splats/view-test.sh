export NODE_PATH=$(dirname $(dirname $(find ~/.npm/_npx -path '*/playwright/package.json' |head -1))) TEST_SHELL=$(find ~/Library/Caches/ms-playwright/chromium_headless_shell-1255 -name chrome-headless-shell|head -1)
.runtime/splats/env/bin/python skills/vehicle-splats/viewer.py && node .runtime/splats/viewer-test.cjs
