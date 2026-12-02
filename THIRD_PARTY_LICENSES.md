# Third-party licenses and rights

Glitter DevHub is published by Glitter.kr under the [MIT License](LICENSE) for its own source and documentation. The historical source scope is described in [LICENSE_SCOPE.md](LICENSE_SCOPE.md). External components retain their own licenses and copyright notices. The MIT grant does not apply to member content, separately owned assets, personal data, deployment secrets, or Glitter.kr branding.

## Python dependencies

The application declares 14 direct requirements in `requirements.txt`; some are version ranges. The [license inventory](docs/audit/license-inventory.md) records 39 distributions observed in the local virtual environment, including direct, transitive and packaging tools. Observed versions describe that environment only. Package licenses and copyright notices are included in each installed distribution's `.dist-info` license files. If distributing a bundled environment, wheelhouse or executable package, preserve those files and any component-specific notices. A source checkout containing only `requirements.txt` does not redistribute the installed Python packages.

The observed license families include MIT, MIT-0, MIT-CMU, BSD-3-Clause, Apache-2.0, MPL-2.0 and Python Software Foundation license material. The `uvloop` distribution contains both MIT and Apache-2.0 license files; do not collapse them into Glitter DevHub's MIT notice. `certifi` includes a Mozilla-derived CA certificate bundle under MPL-2.0. Pillow's bundled native components require the distribution-specific license review described in the inventory. Follow each component's actual license when redistributing it; this file does not replace its full text.

For a source-only Git checkout, the Python packages are declared runtime dependencies, not vendored components of that checkout. A separately installed server environment is a distinct operational use of those packages. If Glitter.kr distributes a virtual environment, wheelhouse, executable or container image, the exact binary artifact, native libraries, package license files, required notices and applicable source/relinking obligations must be reviewed together. The installed Pillow wheel's SBOM marks FriBiDi and libimagequant optional; it does not by itself prove that either library is included in a future distributed artifact. Do not infer overall binary-distribution compliance from this source-only notice.

## Frontend and repository assets

The repository does not declare an external JavaScript package manager, CSS framework, web font or font file. `app/static/icons.svg` has no embedded provenance or license notice, so ownership and any external icon source remain **Not Verified**. `app/static/favicon.svg` and shared favicon assets involve Glitter.kr branding; the MIT source license does not grant brand use. The shared favicon directory is supplied outside this repository through `_conf_` and requires separate inventory before redistribution. `app/static/css/theme-hue.css` is generated from the project-owned `scripts/generate_theme_hues.mjs` source; no separate third-party stylesheet is declared.

Optional API documentation routes preserve `/docs` and `/redoc` as same-origin redirects to the authorized `/openapi.json` schema. Production configuration disables those routes. This source distribution does not vendor or load Swagger UI, ReDoc, their fonts or OAuth redirect assets. Adding an interactive viewer later requires a separately verified version, license, notices and same-origin CSP review.

## Notices and distribution

Keep external package license files and copyright notices with any packaged dependencies. Preserve Apache-2.0 notices where supplied; review MPL-2.0 source and notice obligations for any modified or redistributed covered files. This repository does not currently bundle those Python packages or contain a verified external NOTICE requiring a root `NOTICE` file. No empty `licenses/` directory or duplicate license texts were created. See the [license audit](docs/audit/license-audit.md) for evidence and unresolved items.
