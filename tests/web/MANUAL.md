# Web UI manual acceptance checklist

Run the API with a working pack and open the UI. These checks require a browser and have not been asserted by the static tests.

- [ ] AT-05.1: Submit the common golden response through an API stub; verify masked message and placeholders, token labels and normalisation, entities, weighted path, intent and alternatives, urgency and route, and each stage timing. No raw masked value appears.
- [ ] AT-05.2: Inspect the request: `explain` is true; check the displayed edge endpoints and weights against the response.
- [ ] AT-05.3: Using only a keyboard, select a sample, submit, focus each token and open a path node. Check the visible focus indicator and graph details. Check Ctrl+Enter.
- [ ] At 360 px, exercise all four views without horizontal page scroll; wide result tables may scroll within their container.
- [ ] Check text and control contrast at least 4.5:1; verify urgency is labelled with text as well as colour.
- [ ] Check a 4xx and an unavailable service: errors are inline, and the prior result is faded.
- [ ] Switch packs and verify the active header and subsequent requests; compare two messages and inspect returned concepts.
- [ ] Benchmark 404 displays the no-results state. With real scores, check every number and CI against the response, Hindi-English labelling, chart series and provenance.
- [ ] Insights shows the replay banner when returned. Open a queued item, inspect candidates, submit feedback and exercise the homograph confirmation and error states.
