// Combine the discovered public catalog with the four hand-designed originals.
// Public listing determines membership; preserve the original order and custom art.
(() => {
  const originals = window.ARCADE_GAMES;
  const discovered = window.ITCH_GAMES;
  if (!Array.isArray(discovered) || !discovered.length) return;
  const canonical = url => url.replace(/\/$/, '');
  const overrides = new Map(originals.map(game => [canonical(game.url), game]));
  const byURL = new Map(discovered.map(game => [canonical(game.url), game]));
  const known = originals.filter(game => byURL.has(canonical(game.url))).map(game => {
    const fresh = byURL.get(canonical(game.url));
    return {...fresh, ...game, web: fresh.web, embed: game.embed || fresh.embed || ''};
  });
  const newGames = discovered.filter(game => !overrides.has(canonical(game.url)));
  window.ARCADE_GAMES = [...known, ...newGames];
})();
