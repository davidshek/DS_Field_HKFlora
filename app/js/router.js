/**
 * Minimal Hash Router for pure static PWA hosting (Synology / GitHub Pages / localhost).
 * Routes:
 *   #/browse
 *   #/traits[?sel=t1,t2&organ=leaf]
 *   #/glossary[?organ=leaf&q=...]
 *   #/study
 *   #/notebook[?tab=map|sightings|saved|offline]
 *   #/taxon/family/<id>
 *   #/taxon/genus/<id>
 *   #/taxon/species/<id>[?hl=traitId]
 */
export function parseRoute() {
  const raw = (window.location.hash || '#/browse').replace(/^#/, '');
  const [pathPart, queryPart] = raw.split('?');
  const segs = pathPart.split('/').filter(Boolean);
  const params = new URLSearchParams(queryPart || '');

  if (segs[0] === 'taxon' && segs.length >= 3) {
    return {
      name: 'detail',
      tab: 'browse',
      rank: segs[1],
      id: decodeURIComponent(segs[2]),
      params,
    };
  }
  const tab = ['browse', 'keys', 'traits', 'glossary', 'study', 'notebook'].includes(segs[0])
    ? segs[0]
    : 'browse';
  return { name: tab, tab, params };
}

export function navigate(hashPath) {
  const target = hashPath.startsWith('#') ? hashPath : `#${hashPath}`;
  if (window.location.hash === target) {
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  } else {
    window.location.hash = target;
  }
}

export function taxonUrl(rank, id, hl = '') {
  const base = `#/taxon/${rank}/${encodeURIComponent(id)}`;
  return hl ? `${base}?hl=${encodeURIComponent(hl)}` : base;
}
