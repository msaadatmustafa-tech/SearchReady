# Architecture and audit scope

`searchready.py` provides the stable metadata audit. `release_audit.py` adds deterministic snapshot, link-graph and baseline comparison layers. It counts distinct links between pages and uses compact descriptions for body duplicate groups. The browser only renders the current results page, and the public demo is generated from the same analyzer.

## Report contract

Schema version 2 retains `findings`, `summary`, and `page_metrics`. A finding identity is the relative HTML path, rule ID and stable evidence key. Baselines from the original metadata CLI match path and rule. Version 1 snapshot reports use evidence text for compatibility. Severity increases count as new, and removed findings count as resolved.

The link resolver treats root-relative and directory-index links as paths within the snapshot. Static routes with server rewrites, deployment base paths, absolute HTTP URLs and runtime redirects need additional checks. Visible-text counts are syntax-level heuristics and do not apply CSS or render JavaScript. The dashboard is for local use.

## Alternatives

| Tool | Useful when |
| --- | --- |
| [Lighthouse](https://developer.chrome.com/docs/lighthouse/overview) | Testing a browser-rendered URL for performance, accessibility or SEO |
| [htmltest](https://github.com/wjdp/htmltest) | Checking a broad set of internal and external references in generated HTML |
| SearchReady | Reviewing offline snapshot-level metadata, HTML navigation and check-by-check baseline drift before deployment |

Use SearchReady next to browser and production monitoring when the workflow requires live behavior.
