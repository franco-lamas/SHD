# Simple Homebroker Data API (SHDA)

## Changelog

### v0.1-rc1
- Add authenticated Online and Resumido portfolio read APIs with structured pandas results.
- Deprecate `account()`; it will receive no further updates and be removed in a future version.
- Align package license metadata with the repository's Apache License 2.0.

### v0.0.4
- Added optional order book depth with `include_depth=True`.
- Added automatic PyPI publishing on GitHub release.
- Breaking: removed deprecated BYMA `48hs` settlement from panel APIs; use `spot` or `24hs` instead.

### v0.0.4-rc5
- Added optional GetByPanel order book depth columns with `include_depth=True`.
- Breaking: removed deprecated BYMA `48hs` settlement from panel APIs; use `spot` or `24hs` instead.

### v0.0.4-rc3
- Minor fixes in Portfolio by date.

### v0.0.4-rc2
- Fixed Portfolio by date methods.

### v0.0.4-rc1
- Updated requirements.
- Added License.
- Added Portfolio class.

### v0.0.3
- Updated requirements.txt
- Working login exceptions.
- Added daily history function.
- Fixed requirements.txt
- Added repos panel
- Added Gitub workflow to auto build and upload package

### missing version control
- Panels for bonds, bluechips, galpones, indexes, options and favorites working
- Working account balance, still needed to be formated
