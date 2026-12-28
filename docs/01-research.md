# Research and decision record
Date: 2026-12-17. Scope: targeted public market and source review, not exhaustive market coverage, installed competitor tests or trademark clearance. Branch URLs are mutable; pin commits and record file hashes before comparative benchmarking.

## Evidence of harm
- Ziemann et al., 2016, Genome Biology: about one-fifth of examined papers with supplementary Excel gene lists contained erroneous conversions. https://doi.org/10.1186/s13059-016-1044-7
- Abeysooriya et al., 2021, PLOS Computational Biology: follow-up research on spreadsheet gene conversions. https://doi.org/10.1371/journal.pcbi.1008984
- Public Health England, 4 October 2020 (updated 5 October): 15,841 cases omitted from reported figures in a data-loading incident. Official source does not establish exact spreadsheet cause. BMJ reporting discusses potential row-limit cause. https://www.gov.uk/government/news/phe-statement-on-delayed-reporting-of-covid-19-cases ; https://www.bmj.com/content/371/bmj.m3891.short
- Microsoft describes leading zeros, 15-digit precision, import-as-text and automatic data conversion controls. Existing prevention is a competitor, not a reason to imply the risk is universal. https://support.microsoft.com/en-us/excel/keeping-leading-zeros-and-large-numbers ; https://techcommunity.microsoft.com/blog/microsoft365insiderblog/control-data-conversions-in-excel-for-windows-and-mac/4215336/
- OWASP describes CSV formula injection and save/reopen mitigation pitfalls. https://owasp.org/www-community/attacks/CSV_Injection ; https://wstg.owasp.org/latest/11-Injection/18-CSV_Injection/

## Competitor source observations (directly inspected, not executed)
| Upstream source | Observation | Design consequence |
|---|---|---|
| https://raw.githubusercontent.com/simonw/csv-diff/main/csv_diff/__init__.py | load_csv constructs dicts from header/value pairs then indexes by key; duplicates overwrite; excess fields are not represented; compare assumes a nonempty row map | Keep shape and multiplicity; reject invalid keys; support header-only files |
| https://raw.githubusercontent.com/wireservice/csvkit/master/csvkit/utilities/csvlook.py | delegates table loading to agate; offers no-inference switch | Text always canonical in our core |
| https://raw.githubusercontent.com/frictionlessdata/frictionless-py/main/frictionless/formats/csv/parser.py | dialect sampling/sniffing, CSV reader, separate writer; typed schema handled in broader system | Explicit input settings; reuse established schema concepts |
| https://raw.githubusercontent.com/paulfitz/daff/master/coopy/CompareTable.hx | alignment abstraction with optional SQL path | Avoid complex inferred alignment |
| https://raw.githubusercontent.com/wyn-cmd/csv-preflight/main/csv_preflight.py | fallback decoding, heuristic delimiter detection, quote-parity record buffering, structural checks | Strict explicit encoding, bounded inputs and quote grammar; preflight is not unique |

## Close competitors (public documentation only; claims not reproduced)
- https://github.com/jjggm/open-data-csv-audit — offline quality checks, source hashes and redacted JSON. https://github.com/arysbey/DataTriage — preserves CSV text, cleaning and change previews, disclosed escaping.
- https://calamo.io/ — local keyed comparison, leading-zero pairing diagnostics, free browser and paid Pro. https://utilitiesbunker.com/tools/excel-csv-damage-check — conversion risk checks. https://www.toolsorcerer.com/csv_excel_round_trip_tester — controlled CSV simulation, not universal Excel behavior. https://apify.com/davidcondrey/wl-csv-roundtrip — schema-aware hazard reports, overlaps strongly; paid hosted service. https://chromewebstore.google.com/detail/csv-integrity-lab-%E2%80%94-resea/iopkocjmbfbdheiecenkcfbghnofdlek — conversion hazard research preview.

## Standards
RFC 4180 (informational): https://www.rfc-editor.org/rfc/rfc4180.html ; CSVW: https://www.w3.org/TR/tabular-data-model/ ; Frictionless Table Schema physical vs logical representation: https://specs.frictionlessdata.io/table-schema/ ; Python reader semantics: https://docs.python.org/3/library/csv.html . No claim of full conformance to any standard.

## Differentiation hypothesis and kill criteria
The value is a workflow (preflight + actual independent export comparison + explicit contract + conservative evidence + corpus) not a novel parser or novel rule. Prefer contributing upstream if it is simpler to deliver the same workflow. Before investing beyond prototype: pin and run at least csv-diff, csv-preflight and one schema validator on common synthetic cases; compare outcome correctness, incomplete results, output privacy, install effort and workflow steps. Review at least one direct local GUI manually. Keep version/config/commands and raw logs; never represent inaccessible competitors as missing features. Interview at least 5 relevant volunteers (data operations, research, spreadsheet users); target >=3 with an actual recurring import/export problem and >=3 able to complete the prototype workflow. These are planning thresholds, not statistical market proof. If users cannot articulate a material advantage over existing free tooling, pivot to a corpus/adapter contribution or stop. No claimed adoption, uniqueness, performance or market size. Name/package/trademark availability remains unknown.
