// Adapted from @hmharness/web, packages/web/src/page/sse.ts:18-48 (MIT).
// Copyright (c) 2026 hmharness contributors. See ../../licenses/HMHarness-MIT.txt.
// Changed for local-only cookies, a SQLite cursor, and React lifecycle.
export function subscribe(cursor: number, changed: () => void, connected: (on: boolean) => void) {
  const es = new EventSource('/api/events?after=' + cursor);
  // reconnect dedup (docx): the server replays missed events via Last-Event-ID;
  // drop anything whose id we already applied (belt-and-braces vs double render)
  var seenEvtIds: Record<string, number> = Object.create(null);
  ['update'].forEach(function (evName) {
    es.addEventListener(evName, function (e) {
      var id = (e as MessageEvent).lastEventId;
      if (id) {
        if (seenEvtIds[id]) { e.stopImmediatePropagation(); return; }
        seenEvtIds[id] = 1;
        var ks = Object.keys(seenEvtIds);
        if (ks.length > 4000) ks.slice(0, 2000).forEach(function (k) { delete seenEvtIds[k]; });
      }
    }, true); // capture: runs BEFORE the per-event handlers below
  });
  let wasConnected = false;
  es.onopen = function () {
    connected(true);
    if (wasConnected) changed();
    wasConnected = true;
  };
  es.onerror = () => connected(false);
  es.addEventListener('update', changed);
  return () => es.close();
}
