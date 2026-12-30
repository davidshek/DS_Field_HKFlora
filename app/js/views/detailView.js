/**
 * View 3: Bilingual Side-by-Side Detail View (Family / Genus / Species) — v3.0.0
 * Phase 3 Upgraded:
 * - Item #2: Every section (Quick-ID, Photo Checklist, Organ Cards, Illustration, Sightings, Keys, Children)
 *            is collapsible/expandable with persisted preferences + 1-tap "全部收合 / 全部展開"!
 * - Item #3: Mobile HK Herbarium illustration fix (no lazy-load, no-referrer, www fallback retry + friendly offline/retry card).
 * - Item #4: Verified CUHK & native HKCWW authority links (zero 404s).
 * - Item #6: Reference/科屬口訣.txt merged verbatim (classic 1-line verses + expandable Feature Poems with transparent source tags).
 * - Item #8: Dual-system FOHK (Old) vs International APG IV / PPG I family comparison box on every Species/Genus/Family page.
 */
import {
  buildExternalLinks,
  esc,
  explainLatinName,
  fmtZh,
  formatFloralFormulaHtml,
  getAfcdOtherTreesForSpecies,
  getCeddTreesForSpecies,
  getCnFloraInfo,
  getDsdTreesForSpecies,
  getEcoRiversForSpecies,
  getEffectivePhotoRecord,
  getFamilyDetail,
  getFamilyGuides,
  getFloralDiagramImage,
  getFloralDiagrams,
  getGenusDetail,
  getHaLargeTreesForSpecies,
  getHkClassics,
  getHkFunStories,
  getHkHerbInfo,
  getHkNaturalist,
  getHkOutdoor,
  getHkPoisonInfo,
  getHkTreeGuide,
  getHkTreeOmnibus,
  getInsectById,
  getKubitzki,
  getLatinDict,
  getMabberleyDict,
  getOvtTreesForSpecies,
  getSightingsForTaxon,
  getSpeciesDetail,
  getTaxonInsectInfo,
  getTaxonNote,
  getTaxonTags,
  getTreeWalkPanelsForSpecies,
  getTripsForSpecies,
  getTwFernDrawing,
  getTwFernInfo,
  isBookmarked,
  isInCompare,
  isKnown,
  isSectionCollapsed,
  isSeen,
  isVaultUnlocked,
  lookupBiblePlants,
  lookupHkClassicsForTaxon,
  lookupHkNaturalistForTaxon,
  lookupKubitzkiForTaxon,
  lookupMabberleyAuthors,
  lookupMabberleyEntry,
  PHOTO_SHOTS,
  resolveFloralDiagramForTaxon,
  saveLocal,
  saveTaxonNote,
  setManySectionsCollapsed,
  showToast,
  state,
  taxonDisplayZh,
  toggleBookmark,
  toggleCompare,
  toggleKnown,
  togglePhotoShot,
  togglePhotoTrait,
  toggleSectionCollapsed,
  toggleSeen,
} from '../store.js';
import { getBackTarget, goBack, navigate, taxonUrl } from '../router.js';
import { QUICK_ID_SCHEMA } from '../compareModal.js';
import { openLightbox, openSightingModal } from './notebookView.js';
import { openTagModal } from '../tagModal.js';
import { openQuickAddToTripModal } from '../tripModal.js';
import { LATIN_SOURCE_META, openDictModal, renderBiblePlantCard } from '../dictModal.js';
import { HKNAT_TOPIC_META } from './botanyView.js';
import { querySpeciesInHkTreeApis } from '../hkTreeApi.js';

const ORGAN_META = [
  { id: 'habit', zh: '習性與整體', en: 'Habit' },
  { id: 'stem', zh: '莖與枝幹', en: 'Stem & Branches' },
  { id: 'leaf', zh: '葉', en: 'Leaf' },
  { id: 'flower', zh: '花序與花', en: 'Inflorescence & Flower' },
  { id: 'fruit', zh: '果實與種子', en: 'Fruit & Seed' },
];

const FERN_ORGAN_META = [
  { id: 'habit', zh: '習性與植株', en: 'Habit' },
  { id: 'stem', zh: '根狀莖與莖', en: 'Rhizome & Stem' },
  { id: 'leaf', zh: '葉柄、葉片與葉脈', en: 'Frond, Stipe & Veins' },
  { id: 'flower', zh: '能育葉與孢子葉', en: 'Fertile Frond' },
  { id: 'fruit', zh: '孢子囊群、囊群蓋與孢子', en: 'Sori, Indusia & Spores' },
];

const PROFILE_LABELS = {
  growthForm: '常見習性 Growth Form',
  leafArrangement: '葉序 Leaf Arrangement',
  leafType: '葉型 Leaf Type',
  leafMargin: '葉緣 Leaf Margin',
  leafTexture: '葉質 Leaf Texture',
  leafIndumentum: '葉部毛被 Indumentum',
  plantSex: '植物性別 Plant Sex',
  inflType: '常見花序 Inflorescence',
  flowerColor: '常見花色 Flower Color',
  fruitType: '果實類型 Fruit Type',
  fruitColor: '常見果色 Fruit Color',
};

function renderCollapseChevron(isCollapsed) {
  return `<span class="collapse-chevron" aria-hidden="true">${isCollapsed ? '▸ 展開' : '▾ 收合'}</span>`;
}

export async function renderDetailView(root, rank, id, params) {
  root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入植物雙語詳情…</p></div>`;

  let detail = null;
  let guideData = null;
  if (rank === 'family') {
    const [d, guides] = await Promise.all([getFamilyDetail(id), getFamilyGuides()]);
    detail = d;
    guideData = guides?.families?.[id] || null;
  } else if (rank === 'genus') {
    const [d, guides] = await Promise.all([getGenusDetail(id), getFamilyGuides()]);
    detail = d;
    guideData = guides?.genera?.[id] || null;
  } else {
    detail = await getSpeciesDetail(id);
  }

  if (!detail) {
    root.innerHTML = `<div class="empty-state">搵唔到呢個分類項目（${esc(id)}）。<br/><br/><a href="#/browse" class="btn btn-primary">返回香港分類</a></div>`;
    return;
  }

  const focusTraitId = params?.get('hl') || '';
  const zhTitle = taxonDisplayZh(detail);
  const fam = rank === 'family' ? null : state.famById.get(detail.familyId);
  const gen = rank === 'species' ? state.genById.get(detail.genusId) : null;
  const bookmarked = isBookmarked(rank, id);
  const seen = rank === 'species' ? isSeen(id) : false;
  const known = rank === 'species' ? isKnown(id) : false;
  const inCmp = rank === 'species' ? isInCompare(id) : false;
  const extLinks = buildExternalLinks(rank, detail);
  const sightings = getSightingsForTaxon(id);
  const savedNote = getTaxonNote(rank, id);
  const taxonTags = getTaxonTags(rank, id);
  const speciesTrips = rank === 'species' ? getTripsForSpecies(id) : [];
  const photoRec = getEffectivePhotoRecord(rank, id);

  const prefs = state.prefs;
  const isKfbg = detail.zhSrc === 'kfbg' || detail.src === 'kfbg';
  const isFernTaxon = !!(detail.isFern || isKfbg);
  const organList = isFernTaxon ? FERN_ORGAN_META : ORGAN_META;
  const zhSourceTitle = isKfbg ? '香港植物誌・蕨類植物門 (KFBG 2003)' : '深圳植物誌 (ZH)';

  const fohkOrgans = detail.fohk?.organs || {};
  const foszOrgans = detail.fosz?.organs || {};
  const fohkFull = organList.map((o) => fohkOrgans[o.id]).filter(Boolean).join(' ');
  const foszFull = organList.map((o) => foszOrgans[o.id]).filter(Boolean).join('');
  // For KFBG Hong Kong Chinese-only ferns (no FOHK EN text), render a clean full-width HK Chinese layout!
  const effectiveLayout = (isKfbg && !fohkFull) ? 'zh' : prefs.compareLayout;
  const colsCls = `compare-cols${prefs.swapCols ? ' swapped' : ''} mode-${effectiveLayout}`;

  const matchedTraits = (detail.traits || []).map((tid) => state.traitById.get(tid)).filter(Boolean);
  const hlEnTerms = buildHighlightRegexes(matchedTraits, 'en', focusTraitId);
  const hlZhTerms = buildHighlightRegexes(matchedTraits, 'zh', focusTraitId);

  // Track all collapsible section keys rendered on this page (for "全部收合 / 全部展開")
  const pageSectionKeys = [];
  const regKey = (k) => {
    if (!pageSectionKeys.includes(k)) pageSectionKeys.push(k);
    return k;
  };

  let compareHtml = '';
  if (prefs.compareMode === 'organ' && (fohkFull || foszFull)) {
    compareHtml = organList.map((o) => {
      const enRaw = fohkOrgans[o.id] || '';
      const zhRaw = foszOrgans[o.id] || '';
      if (!enRaw && !zhRaw) return '';
      const organTraits = matchedTraits.filter((t) => t.organ === o.id);
      const cKey = regKey(`organ_${o.id}`);
      const collapsed = isSectionCollapsed(cKey);
      return `
        <section class="organ-compare-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
          <div class="organ-compare-head collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}">
            <span class="organ-compare-title">
              ${esc(o.zh)} <span style="font-weight:500; opacity:0.75;">${esc(o.en)}</span>
            </span>
            <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap; margin-left:auto;">
              <div class="pill-bar" style="gap:4px;">
                ${organTraits.slice(0, 6).map((t) => `<a href="#/traits?sel=${encodeURIComponent(t.id)}&organ=${o.id}" class="badge badge-both" data-no-toggle title="按此查其他具備「${esc(t.zh)}」的香港植物">${esc(t.zh)}</a>`).join('')}
              </div>
              ${renderCollapseChevron(collapsed)}
            </div>
          </div>
          <div class="collapsible-body">
            <div class="${colsCls}">
              <div class="compare-col col-en">
                <div class="col-lang-tag">Flora of Hong Kong (EN)</div>
                <div>${enRaw ? highlightText(enRaw, hlEnTerms, prefs.highlightTraits) : (fohkFull ? '<span class="missing-col">此部位未單獨描述（詳見其他部位或完整原文）</span>' : renderMissingHint('EN', extLinks))}</div>
              </div>
              <div class="compare-col col-zh">
                <div class="col-lang-tag">${esc(zhSourceTitle)}</div>
                <div>${zhRaw ? highlightText(fmtZh(zhRaw), hlZhTerms, prefs.highlightTraits) : (foszFull ? '<span class="missing-col">此部位未單獨描述（詳見其他部位或完整原文）</span>' : renderMissingHint('ZH', extLinks))}</div>
              </div>
            </div>
          </div>
        </section>`;
    }).join('');
  } else {
    const cKey = regKey('organ_full');
    const collapsed = isSectionCollapsed(cKey);
    compareHtml = `
      <section class="organ-compare-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
        <div class="organ-compare-head collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}">
          <span class="organ-compare-title">${isKfbg && !fohkFull ? '完整形態描述（香港植物誌・蕨類植物門）' : '完整形態描述（左右對照）'}</span>
          ${renderCollapseChevron(collapsed)}
        </div>
        <div class="collapsible-body">
          <div class="${colsCls}">
            <div class="compare-col col-en">
              <div class="col-lang-tag">Flora of Hong Kong (EN)</div>
              <div>${fohkFull ? highlightText(fohkFull, hlEnTerms, prefs.highlightTraits) : renderMissingHint('EN', extLinks)}</div>
            </div>
            <div class="compare-col col-zh">
              <div class="col-lang-tag">${esc(zhSourceTitle)}</div>
              <div>${foszFull ? highlightText(fmtZh(foszFull), hlZhTerms, prefs.highlightTraits) : renderMissingHint('ZH', extLinks)}</div>
            </div>
          </div>
        </div>
      </section>`;
  }

  const extraRows = [
    { key: 'extra_loc', title: '產地與分佈 Locality & Distribution', en: [detail.fohk?.loc, detail.fohk?.dist].filter(Boolean).join('\n'), zh: [detail.fosz?.loc, detail.fosz?.dist].filter(Boolean).join('\n') },
    { key: 'extra_eco', title: '生境、用途與備註 Ecology & Uses', en: [detail.fohk?.eco, detail.fohk?.uses, detail.fohk?.notes].filter(Boolean).join('\n'), zh: [detail.fosz?.eco, detail.fosz?.uses, detail.fosz?.notes].filter(Boolean).join('\n') },
  ].filter((r) => r.en || r.zh);

  const extraHtml = extraRows.map((r) => {
    const cKey = regKey(r.key);
    const collapsed = isSectionCollapsed(cKey);
    return `
      <section class="organ-compare-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
        <div class="organ-compare-head collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}">
          <span class="organ-compare-title">${esc(r.title)}</span>
          ${renderCollapseChevron(collapsed)}
        </div>
        <div class="collapsible-body">
          <div class="${colsCls}">
            <div class="compare-col col-en">${r.en ? esc(r.en).replace(/\n/g, '<br/>') : '<span class="missing-col">—</span>'}</div>
            <div class="compare-col col-zh">${r.zh ? esc(fmtZh(r.zh)).replace(/\n/g, '<br/>') : '<span class="missing-col">—</span>'}</div>
          </div>
        </div>
      </section>`;
  }).join('');

  const guideHtml = (rank === 'family' || rank === 'genus')
    ? renderTaxonFieldGuideCard(rank, detail, guideData, regKey)
    : renderSpeciesQuickIdCard(detail, photoRec, regKey);
  const vaultOpen = isVaultUnlocked();
  const isCnOnly = detail.src === 'cn';
  const isTwFernOnly = detail.src === 'twfern';
  const twFernInfo = (vaultOpen && (rank === 'species' || rank === 'family')) ? (detail.twFern || getTwFernInfo(rank, id)) : null;
  const twFernHtml = twFernInfo ? renderTwFernCard(rank, twFernInfo, detail, regKey) : '';
  const hkTreeInfo = vaultOpen ? (detail.hkTree || getHkTreeGuide(rank, id)) : null;
  const hkTreeHtml = hkTreeInfo ? renderHkTreeCard(rank, hkTreeInfo, regKey) : '';
  const hkOmnibusInfo = (vaultOpen && rank === 'species') ? (detail.hkOmnibus || getHkTreeOmnibus(id)) : null;
  const hkOmnibusHtml = hkOmnibusInfo ? renderHkOmnibusCard(hkOmnibusInfo, regKey) : '';
  const hkPoisonInfo = (vaultOpen && rank === 'species') ? getHkPoisonInfo(id) : null;
  const hkPoisonHtml = hkPoisonInfo ? renderHkPoisonCard(hkPoisonInfo, regKey) : '';
  const hkHerbInfo = (vaultOpen && rank === 'species') ? getHkHerbInfo(id) : null;
  const hkHerbHtml = hkHerbInfo ? renderHkHerbCard(hkHerbInfo, regKey) : '';
  const hkFunStories = vaultOpen ? getHkFunStories(rank, id) : [];
  const hkFunHtml = hkFunStories.length ? renderHkFunCard(hkFunStories, regKey) : '';
  const cnFloraInfo = (vaultOpen && (rank === 'family' || rank === 'genus')) ? getCnFloraInfo(rank, id) : null;
  const kubHit = (vaultOpen && (rank === 'family' || rank === 'genus') && state.kubitzki) ? lookupKubitzkiForTaxon(rank, id) : null;
  const cnFloraHtml = (cnFloraInfo || kubHit)
    ? renderCnFloraCard(rank, cnFloraInfo, kubHit, regKey)
    : ((vaultOpen && (rank === 'family' || rank === 'genus') && !state.kubitzki) ? `<div id="kub-lazy-slot"></div>` : '');
  const cnKeyHtml = (rank === 'family' && cnFloraInfo?.flora?.k) ? renderCnGenusKeyCard(cnFloraInfo.flora, cnFloraInfo.apgAlias, regKey) : '';
  const mabCardHtml = (vaultOpen && (rank === 'family' || rank === 'genus')) ? renderMabberleyCard(rank, detail, regKey) : '';
  const etymSci = (detail.sciShort || detail.sci || '').trim();
  const etymFullSci = (detail.sci || detail.sciShort || '').trim();
  const etymHtml = vaultOpen ? renderLatinEtymologyCard(rank, etymSci, etymFullSci, regKey) : '';
  const bibleCardHtml = vaultOpen ? renderBibleCard(rank, etymSci, rank === 'family' ? id : '', regKey) : '';
  const hkNatCardHtml = vaultOpen ? renderHkNatCard(rank, id, regKey) : '';
  const hkClassicsHtml = vaultOpen ? renderHkClassicsCard(rank, id, detail, isFernTaxon, regKey) : '';
  const hkTreeLocHtml = (vaultOpen && rank === 'species') ? renderHkTreeLocationsCard(id, detail, regKey) : '';
  const hkInsectsInfo = (vaultOpen && (rank === 'species' || rank === 'genus')) ? getTaxonInsectInfo(rank, id) : null;
  const hkInsectsHtml = hkInsectsInfo ? renderHkInsectsCard(rank, hkInsectsInfo, detail, regKey) : '';
  const photoHtml = renderPhotoChecklistCard(rank, id, photoRec, regKey);
  const illusHtml = (detail.illus || detail.illusDesc) ? renderIllusCard(detail, zhTitle, regKey) : '';
  const sightingsHtml = renderSightingsCard(sightings, savedNote, regKey);
  const keysHtml = (detail.keyEn?.length || detail.keyZh?.length) ? renderKeysPanel(detail, rank, id, regKey) : '';
  const childrenHtml = renderChildrenList(rank, detail, regKey);

  const indTraits = matchedTraits.filter((t) => t.organ === 'indumentum');
  const fernTraits = matchedTraits.filter((t) => t.organ === 'fern');
  const allCollapsed = pageSectionKeys.length > 0 && pageSectionKeys.every((k) => isSectionCollapsed(k));
  const backTarget = getBackTarget();

  root.innerHTML = `
    <div class="detail-nav-bar" style="display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:10px;">
      <button type="button" id="btn-detail-back" class="btn btn-sm btn-soft" title="${esc(backTarget.label)}（保留原本位置）">← ${esc(backTarget.label)}</button>
      <nav class="breadcrumb" aria-label="分類階層" style="margin:0;">
        <a href="#/browse">香港植物</a>
        ${fam ? `<span>›</span><a href="${taxonUrl('family', fam.id)}">${esc(taxonDisplayZh(fam) || fam.sci)} (${esc(fam.sci)})</a>` : ''}
        ${gen ? `<span>›</span><a href="${taxonUrl('genus', gen.id)}">${esc(taxonDisplayZh(gen) || gen.sci)} (<span class="sci-name">${esc(gen.sci)}</span>)</a>` : ''}
        <span>›</span><strong>${esc(zhTitle || detail.sci)}</strong>
      </nav>
    </div>

    <header class="detail-header">
      <div class="detail-title-row">
        <div>
          <h1 class="detail-zh">${esc(zhTitle || detail.sci)} ${known ? '<span class="known-logo" title="已認得">🎓</span>' : ''}</h1>
          <div class="detail-sci">${esc(detail.sci)}</div>
          ${detail.en ? `<div class="detail-en">${esc(detail.en)}</div>` : ''}
          ${detail.zhSZ && fmtZh(detail.zhSZ) !== detail.zhHK && detail.zhHK ? `<div class="detail-en">深圳植物誌名稱：${esc(fmtZh(detail.zhSZ))}</div>` : ''}
          ${vaultOpen && detail.zhTW ? `<div class="detail-en" style="color:${detail.zhTW !== zhTitle ? 'var(--ochre)' : 'var(--ink-2)'}; font-weight:600;">🇹🇼 台灣名稱：${esc(detail.zhTW)}${detail.zhTW !== zhTitle ? '（港台異名）' : ''}${detail.twSci && detail.twSci.toLowerCase() !== (detail.sci || '').toLowerCase() ? ` <span style="font-weight:400; color:var(--ink-3);">· 台灣學名：<em>${esc(detail.twSci)}</em></span>` : ''}</div>` : ''}
        </div>
        <div class="detail-actions">
          <button type="button" id="btn-bm" class="btn ${bookmarked ? 'btn-ochre' : ''}">${bookmarked ? '★ 已收藏' : '☆ 收藏'}</button>
          <button type="button" id="btn-tags" class="btn ${taxonTags.length ? 'btn-soft' : ''}">🏷️ 標籤${taxonTags.length ? ` (${taxonTags.length})` : ''}</button>
          ${rank === 'species' ? `<button type="button" id="btn-seen" class="btn ${seen ? 'btn-primary' : ''}">${seen ? '✓ 已見過' : '○ 見過'}</button>` : ''}
          ${rank === 'species' ? `<button type="button" id="btn-known" class="btn ${known ? 'btn-known' : ''}">${known ? '🎓 已認得' : '○ 認得'}</button>` : ''}
          ${rank === 'species' ? `<button type="button" id="btn-trip-add" class="btn ${speciesTrips.length ? 'btn-primary' : 'btn-soft'}" title="快速將本種加入野外行程清單（支援一鍵加入進行中行程或開新行程）">${speciesTrips.length ? `🥾 行程 (${speciesTrips.length})` : '🥾 加入行程'}</button>` : ''}
          ${rank === 'species' ? `<button type="button" id="btn-cmp" class="btn ${inCmp ? 'btn-ochre' : 'btn-soft'}">${inCmp ? '✓ 已在對比' : '⚖️ 加入對比'}</button>` : ''}
          ${(rank === 'family' || rank === 'genus') && !isCnOnly ? `<a href="#/keys?level=${rank}&id=${encodeURIComponent(id)}" class="btn btn-soft">🔑 開啟檢索表</a>` : ''}
          <button type="button" id="btn-add-sighting" class="btn btn-soft">📍 位置與相片 (${sightings.length})</button>
        </div>
      </div>

      <!-- NEW Phase 3 Item #8: Dual-System Taxonomy Bar (FOHK vs International APG IV / PPG I) -->
      ${renderApgSystemBox(rank, detail, fam)}

      <div class="detail-meta-strip">
        <span class="badge ${detail.src === 'both' ? 'badge-both' : isKfbg ? 'badge-fern' : detail.src === 'twfern' ? 'badge-twfern' : (detail.src === 'hktree' || detail.src === 'hkomni') ? 'badge-native' : detail.src === 'poison' ? 'badge-poison' : detail.src === 'hkherb' ? 'badge-herb' : isCnOnly ? 'badge-sz' : 'badge-hk'}">${detail.src === 'both' ? '中英雙語對照' : isKfbg ? '🌿 香港蕨類誌 (KFBG 2003)' : detail.src === 'twfern' ? '🇹🇼 台灣蕨類圖鑑（郭城孟）' : detail.src === 'hktree' ? '🌳 香港觀賞樹木彙編' : detail.src === 'hkomni' ? '🪵 香港樹木彙編（市政局）' : detail.src === 'poison' ? '☠️ 醫管局毒理圖鑑' : detail.src === 'hkherb' ? '🌿 香港中草藥' : isCnOnly ? '🇨🇳 中國維管植物科屬（非香港分佈）' : detail.isHK ? '僅香港植物誌' : '僅深圳植物誌'}</span>
        ${vaultOpen && twFernInfo && rank === 'species' && !isTwFernOnly ? `<span class="badge badge-twfern">🇹🇼 台灣蕨類圖鑑（第 ${esc(twFernInfo.vol)} 冊）</span>` : ''}
        ${vaultOpen && twFernInfo?.redList ? `<span class="badge badge-redlist" title="台灣維管束植物紅皮書評估等級">🔴 台灣紅皮書 ${esc(twFernInfo.redList)}</span>` : ''}
        ${vaultOpen && hkPoisonInfo?.entry?.isFungus ? `<span class="badge badge-poison">🍄 附錄：本地毒菇</span>` : (vaultOpen && hkPoisonInfo ? `<span class="badge badge-poison">☠️ 香港有毒植物</span>` : '')}
        ${vaultOpen && hkHerbInfo ? `<span class="badge badge-herb">🌿 香港中草藥（${esc(Array.from(new Set(hkHerbInfo.entries.map((x) => `第${x.vol}冊`))).join('、'))}）</span>` : ''}
        ${vaultOpen && hkInsectsInfo?.hasDirect ? `<a href="#sec-hk-insects" class="badge badge-host" data-jump-insects title="按此捲動至本頁香港昆蟲寄主生態專卡">🐛 寄主植物 (${hkInsectsInfo.totalDirect} 蟲)</a>` : ''}
        ${vaultOpen && hkInsectsInfo?.butterflies?.length ? `<a href="#/browse?butterfly=1" class="badge badge-butterfly" title="按此瀏覽全港蝴蝶幼蟲寄主植物">🦋 蝴蝶寄主 (${hkInsectsInfo.butterflies.length} 蝶)</a>` : ''}
        ${vaultOpen && detail.kfbgNo ? `<span class="badge badge-fern">KFBG 2003 名錄 #${esc(detail.kfbgNo)}</span>` : ''}
        ${known ? `<span class="badge badge-known">🎓 已認得</span>` : ''}
        ${detail.plantType ? `<span class="badge badge-sz">${esc(detail.plantType)}</span>` : ''}
        ${(() => {
          const idxRec = rank === 'family' ? state.famById.get(id) : (rank === 'genus' ? state.genById.get(id) : state.spById.get(id));
          const ordZh = detail.orderZh || idxRec?.ordZh || '';
          const ordEn = detail.order || idxRec?.ord || '';
          if (!ordZh && !ordEn) return '';
          return `<a href="#/browse?q=${encodeURIComponent(ordEn || ordZh)}" class="badge badge-phylo" title="按此瀏覽同目 (${esc(ordEn)}) 的親緣植物">🌿 ${esc(ordZh || ordEn)}${ordEn && ordZh ? ` ${esc(ordEn)}` : ''}</a>`;
        })()}
        ${detail.native === '原生' ? `<span class="badge badge-native">香港原生</span>` : detail.native ? `<span class="badge badge-exotic">${esc(detail.native)}</span>` : ''}
        ${detail.cap96 ? `<span class="badge badge-protected">⚖️ Cap 96 保護植物</span>` : ''}
        ${detail.cap586 ? `<span class="badge badge-protected">⚖️ Cap 586 瀕危物種</span>` : ''}
        ${detail.flText ? `<span class="badge badge-both">🌸 花期：${esc(detail.flText)}</span>` : ''}
        ${detail.frText ? `<span class="badge badge-sz">🍒 果期：${esc(detail.frText)}</span>` : ''}
        ${photoRec.hasAny ? `<span class="badge badge-native">📷 已影 ${photoRec.shots.length}/${PHOTO_SHOTS.length} 部位</span>` : ''}
        ${taxonTags.map((t) => `<a href="#/browse?tag=${encodeURIComponent(t)}" class="user-tag-chip" title="按此查看全部具 #${esc(t)} 標籤的植物">#${esc(t)}</a>`).join('')}
        ${speciesTrips.map((tr) => `<a href="#/notebook?tab=trips&trip=${encodeURIComponent(tr.id)}" class="badge badge-trip" title="按此跳轉查看此野外行程清單">🥾 ${esc(tr.date)} ${esc(tr.title)}</a>`).join('')}
        ${indTraits.map((t) => `<a href="#/traits?sel=${encodeURIComponent(t.id)}&organ=indumentum" class="badge badge-direct">毛被：${esc(t.zh)}</a>`).join('')}
        ${fernTraits.slice(0, 8).map((t) => `<a href="#/traits?sel=${encodeURIComponent(t.id)}&organ=fern" class="badge badge-fern" title="按此篩選其他具備「${esc(t.zh)}」的香港蕨類">🌿 ${esc(t.zh)}</a>`).join('')}
      </div>

      <!-- 4 Verified Authoritative Reference Quick-Links -->
      <div class="ext-links-bar">
        <span style="font-weight:700; color:var(--ink-2);">🌐 權威資料補充（有網時直達）：</span>
        ${extLinks.map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" class="ext-link-btn ${l.verified ? 'verified' : ''}">${esc(l.label)} ↗</a>`).join('')}
      </div>
    </header>

    <!-- Collapsible Page Control Strip -->
    <div style="display:flex; justify-content:flex-end; align-items:center; gap:8px; margin-bottom:10px; flex-wrap:wrap;">
      <span style="font-size:0.78rem; color:var(--ink-3); margin-right:auto;">💡 點擊任何區塊標題列即可單獨收合／恢復原狀</span>
      <button type="button" id="btn-toggle-all-secs" class="btn btn-sm btn-soft">
        ${allCollapsed ? '📂 一鍵全部展開' : '📁 一鍵全部收合'}
      </button>
    </div>

    ${guideHtml}
    ${vaultOpen && !isFernTaxon ? `<div id="floral-diagram-slot">${state.floralDiagrams ? renderFloralDiagramCard(rank, detail, resolveFloralDiagramForTaxon(rank, detail), regKey) : ''}</div>` : ''}
    ${twFernHtml}
    ${hkPoisonHtml}
    ${hkHerbHtml}
    ${hkTreeHtml}
    ${hkOmnibusHtml}
    ${hkFunHtml}
    ${cnFloraHtml}
    ${mabCardHtml}
    ${etymHtml}
    ${bibleCardHtml}
    ${hkNatCardHtml}
    ${hkClassicsHtml}
    ${hkTreeLocHtml}
    ${hkInsectsHtml}
    ${photoHtml}

    <!-- Reading & Comparison Toolbar -->
    ${((!isCnOnly && !isTwFernOnly) || fohkFull || foszFull) ? `
    <div class="reading-toolbar">
      <div class="segmented" id="mode-seg">
        <button type="button" data-cmode="organ" class="${prefs.compareMode === 'organ' ? 'active' : ''}">器官對齊對照</button>
        <button type="button" data-cmode="full" class="${prefs.compareMode === 'full' ? 'active' : ''}">完整原文對照</button>
      </div>
      <div class="segmented" id="layout-seg">
        <button type="button" data-clayout="side" class="${prefs.compareLayout === 'side' ? 'active' : ''}">左右雙欄</button>
        <button type="button" data-clayout="stack" class="${prefs.compareLayout === 'stack' ? 'active' : ''}">上下對照</button>
        <button type="button" data-clayout="en" class="${prefs.compareLayout === 'en' ? 'active' : ''}">僅英文</button>
        <button type="button" data-clayout="zh" class="${prefs.compareLayout === 'zh' ? 'active' : ''}">僅中文</button>
      </div>
      <div class="pill-bar" style="gap:6px;">
        ${vaultOpen ? `<button type="button" id="btn-tap-dict" class="btn btn-sm ${prefs.tapDict ? 'btn-primary' : 'btn-soft'}" title="開啟後喺英文描述單點任何英文字即可查植物詞典（平時亦可雙擊英文字直接查）">📖 點詞查字典${prefs.tapDict ? '：開' : ''}</button>` : ''}
        <button type="button" id="btn-hl-toggle" class="btn btn-sm ${prefs.highlightTraits ? 'btn-soft' : ''}">高亮特徵詞</button>
        <button type="button" id="btn-swap-cols" class="btn btn-sm">⇄ 左右對調</button>
      </div>
    </div>

    <div class="bilingual-wrap ${(vaultOpen && prefs.tapDict) ? 'tap-dict-active' : ''}">
      ${compareHtml}
      ${extraHtml}
    </div>` : ''}

    <!-- Collapsible Nomenclature & Synonyms -->
    ${(detail.fohk?.nom || detail.fosz?.nom || detail.synonyms?.length) ? `
      <details class="card" style="margin-bottom:14px;">
        <summary style="cursor:pointer; font-weight:700; color:var(--primary);">異名與原始文獻引用（Nomenclature & Synonyms）</summary>
        <div class="${colsCls}" style="margin-top:10px; border-top:1px solid var(--border);">
          <div class="compare-col col-en" style="font-size:0.84rem;">${detail.fohk?.nom ? esc(detail.fohk.nom).replace(/\n/g, '<br/>') : '—'}</div>
          <div class="compare-col col-zh" style="font-size:0.84rem;">${detail.fosz?.nom ? esc(fmtZh(detail.fosz.nom)).replace(/\n/g, '<br/>') : '—'}</div>
        </div>
      </details>` : ''}

    ${illusHtml}
    ${sightingsHtml}
    ${keysHtml}
    ${cnKeyHtml}
    ${childrenHtml}
  `;

  // Bind section collapse / expand toggles (Item #2)
  root.querySelectorAll('[data-toggle-sec]').forEach((head) => {
    const doToggle = (e) => {
      if (e.target.closest('a, button, input, select, [data-no-toggle]')) return;
      const key = head.dataset.toggleSec;
      const nowCollapsed = toggleSectionCollapsed(key);
      const sec = head.closest('.collapsible-sec');
      if (sec) {
        sec.classList.toggle('is-collapsed', nowCollapsed);
        head.setAttribute('aria-expanded', String(!nowCollapsed));
        const chev = head.querySelector('.collapse-chevron');
        if (chev) chev.textContent = nowCollapsed ? '▸ 展開' : '▾ 收合';
      }
      // Update top toggle-all label
      const allBtn = root.querySelector('#btn-toggle-all-secs');
      if (allBtn) {
        const allC = pageSectionKeys.every((k) => isSectionCollapsed(k));
        allBtn.textContent = allC ? '📂 一鍵全部展開' : '📁 一鍵全部收合';
      }
    };
    head.addEventListener('click', doToggle);
    head.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        doToggle(e);
      }
    });
  });

  root.querySelector('#btn-toggle-all-secs')?.addEventListener('click', () => {
    const currentlyAllCollapsed = pageSectionKeys.every((k) => isSectionCollapsed(k));
    setManySectionsCollapsed(pageSectionKeys, !currentlyAllCollapsed);
    renderDetailView(root, rank, id, params);
  });

  // Bind main actions
  root.querySelector('#btn-detail-back')?.addEventListener('click', () => {
    goBack();
  });
  root.querySelector('#btn-bm').addEventListener('click', () => {
    toggleBookmark(rank, id);
    renderDetailView(root, rank, id, params);
  });
  root.querySelector('#btn-tags')?.addEventListener('click', () => {
    openTagModal(rank, id, () => renderDetailView(root, rank, id, params));
  });
  root.querySelector('#btn-seen')?.addEventListener('click', () => {
    toggleSeen(id);
    renderDetailView(root, rank, id, params);
  });
  root.querySelector('#btn-known')?.addEventListener('click', () => {
    toggleKnown(id);
    renderDetailView(root, rank, id, params);
  });
  root.querySelector('#btn-trip-add')?.addEventListener('click', () => {
    openQuickAddToTripModal(detail, () => renderDetailView(root, rank, id, params));
  });
  root.querySelector('#btn-cmp')?.addEventListener('click', () => {
    toggleCompare(id);
    renderDetailView(root, rank, id, params);
  });

  // Family/Genus Field Guide Tab Switcher
  root.querySelector('#fg-tab-seg')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-fgtab]');
    if (!b) return;
    prefs.familyCardTab = b.dataset.fgtab;
    saveLocal();
    renderDetailView(root, rank, id, params);
  });

  // Per-trait 📷 photo checkmark inside Species Quick-ID Card
  root.querySelectorAll('[data-qtrait]').forEach((b) => {
    b.addEventListener('click', () => {
      const added = togglePhotoTrait(rank, id, b.dataset.qtrait);
      showToast(added ? `📷 已標記已影：${b.dataset.qtrait}` : `已取消標記：${b.dataset.qtrait}`, 1500);
      renderDetailView(root, rank, id, params);
    });
  });

  // 7-angle 📷 Photo Shot Checklist buttons
  root.querySelectorAll('[data-pshot]').forEach((b) => {
    b.addEventListener('click', () => {
      const sk = b.dataset.pshot;
      const obj = PHOTO_SHOTS.find((x) => x.key === sk);
      const added = togglePhotoShot(rank, id, sk);
      showToast(added ? `📷 已打卡拍攝：${obj?.zh || sk}` : `已取消拍攝打卡：${obj?.zh || sk}`, 1500);
      renderDetailView(root, rank, id, params);
    });
  });

  const openNewSighting = (presetShots = []) => {
    openSightingModal(
      {
        taxonId: id,
        rank,
        sci: detail.sciShort || detail.sci,
        zh: zhTitle,
        shots: presetShots,
      },
      () => renderDetailView(root, rank, id, params)
    );
  };
  root.querySelector('#btn-add-sighting').addEventListener('click', () => openNewSighting());
  root.querySelector('#btn-add-sighting-2')?.addEventListener('click', () => openNewSighting());
  root.querySelector('#btn-photo-upload-missing')?.addEventListener('click', () => {
    const miss = photoRec.missingShots.map((m) => m.key);
    openNewSighting(miss.slice(0, 3));
  });

  root.querySelectorAll('[data-edit-sighting]').forEach((b) => {
    b.addEventListener('click', () => {
      const rec = state.sightings.find((x) => x.id === b.dataset.editSighting);
      if (rec) openSightingModal(rec, () => renderDetailView(root, rank, id, params));
    });
  });

  // In-place bilingual switcher for HK Poisonous Plants & HK Medicinal Herbs cards
  root.querySelectorAll('[data-lang-switch]').forEach((seg) => {
    seg.addEventListener('click', (e) => {
      const b = e.target.closest('[data-lmode]');
      if (!b) return;
      const mode = b.dataset.lmode;
      const card = seg.closest('.collapsible-sec');
      if (!card) return;
      seg.querySelectorAll('[data-lmode]').forEach((btn) => btn.classList.toggle('active', btn.dataset.lmode === mode));
      card.querySelectorAll('[data-lpane]').forEach((p) => {
        const k = p.dataset.lpane;
        p.hidden = mode !== 'both' && k !== mode;
      });
    });
  });

  if (vaultOpen) {
    root.querySelectorAll('.poison-en-text, .herb-en-text').forEach((el) => {
      el.addEventListener('dblclick', (ev) => {
        if (ev.target.closest('a, button')) return;
        const w = extractWordAtEvent(ev);
        if (w) openDictModal(w, { mode: 'en' });
      });
    });
  }

  // v3.18.0: Interactive AFCD HK Insects & Host Plants Card wiring
  root.querySelector('[data-jump-insects]')?.addEventListener('click', (ev) => {
    ev.preventDefault();
    const sec = root.querySelector('#sec-hk-insects');
    if (!sec) return;
    if (sec.classList.contains('is-collapsed')) {
      const k = sec.dataset.secKey;
      if (k) setSectionCollapsed(k, false);
      sec.classList.remove('is-collapsed');
      sec.querySelector('.collapsible-head')?.setAttribute('aria-expanded', 'true');
    }
    sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  if (hkInsectsInfo?.hasDirect) {
    wireHkInsectsCard(root, hkInsectsInfo);
  }

  // v3.21.0: Lazy-hydrate 《Floral Diagrams》(Ronse De Craene, 2022) 3-tier Floral Diagram & Formula Card
  if (vaultOpen && !isFernTaxon) {
    const fdSlot = root.querySelector('#floral-diagram-slot');
    const hydrateFdCard = (slotEl) => {
      if (!slotEl || !slotEl.isConnected) return;
      const card = slotEl.querySelector('.fd-card');
      if (!card) return;
      const loadVisibleFdImgs = () => {
        if (card.classList.contains('is-collapsed')) return;
        card.querySelectorAll('[data-fd-img-slot]').forEach((imgSlot) => {
          if (imgSlot.dataset.loaded) return;
          imgSlot.dataset.loaded = '1';
          const key = imgSlot.dataset.fdImgSlot;
          const cap = imgSlot.dataset.fdCap || 'Floral Diagram';
          getFloralDiagramImage(key).then((src) => {
            if (!imgSlot.isConnected) return;
            if (!src) {
              imgSlot.innerHTML = `<div style="font-size:0.78rem; color:var(--ink-3); padding:10px;">未能載入花圖式</div>`;
              return;
            }
            imgSlot.innerHTML = `<img src="${src}" alt="${esc(cap)}" class="fd-figure-img" loading="lazy" />`;
            imgSlot.querySelector('img')?.addEventListener('click', () => openLightbox(src, cap));
          });
        });
      };
      // Bind collapse/expand (uses local state for inherited collapsed-by-default cards so user's click loads images immediately!)
      const head = card.querySelector('[data-fd-toggle]');
      if (head && !head.dataset.bound) {
        head.dataset.bound = '1';
        const doFdToggle = (e) => {
          if (e.target.closest('a, button, input, select, [data-no-toggle]')) return;
          const nextCol = !card.classList.contains('is-collapsed');
          card.classList.toggle('is-collapsed', nextCol);
          head.setAttribute('aria-expanded', String(!nextCol));
          const chev = head.querySelector('.collapse-chevron');
          if (chev) chev.textContent = nextCol ? '▸ 展開睇花圖式' : '▾ 收合';
          if (!nextCol) loadVisibleFdImgs();
        };
        head.addEventListener('click', doFdToggle);
        head.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); doFdToggle(e); }
        });
      }
      // Bind Table 3.1 Symbol Legend Lightbox button
      card.querySelectorAll('[data-fd-sym-tbl]').forEach((btn) => {
        if (btn.dataset.bound) return;
        btn.dataset.bound = '1';
        btn.addEventListener('click', async (ev) => {
          ev.stopPropagation();
          const tblKey = btn.dataset.fdSymTbl || '82573tbl3_1';
          const tblTitle = btn.dataset.fdSymTitle || 'Table 3.1 · Floral Diagram Symbols (花圖式標準符號圖例)';
          const orig = btn.textContent;
          btn.textContent = '⏳ 載入圖例…';
          const src = await getFloralDiagramImage(tblKey);
          btn.textContent = orig;
          if (src) openLightbox(src, tblTitle);
          else showToast('暫未能載入符號圖例', 2000);
        });
      });
      // Bind double-click English dictionary lookup on morphology narrative
      card.querySelectorAll('.fd-summary-en').forEach((el) => {
        el.addEventListener('dblclick', (ev) => {
          if (ev.target.closest('a, button')) return;
          const w = extractWordAtEvent(ev);
          if (w) openDictModal(w, { mode: 'en' });
        });
      });
      loadVisibleFdImgs();
    };

    if (state.floralDiagrams) {
      hydrateFdCard(fdSlot);
    } else if (fdSlot) {
      getFloralDiagrams().then(() => {
        if (!fdSlot.isConnected) return;
        const resolved = resolveFloralDiagramForTaxon(rank, detail);
        if (!resolved) {
          fdSlot.remove();
          return;
        }
        fdSlot.innerHTML = renderFloralDiagramCard(rank, detail, resolved, regKey);
        hydrateFdCard(fdSlot);
      });
    }
  }

  // v3.16.0: Lazy-decrypt & display crisp B&W botanical frond/sori line drawing for Taiwan Fern Guides
  const twDrawSlot = root.querySelector('#twfern-drawing-slot');
  if (twDrawSlot && twDrawSlot.dataset.drawKey) {
    const dKey = twDrawSlot.dataset.drawKey;
    const dCap = twDrawSlot.dataset.drawCap || '台灣《蕨類圖鑑》葉形與孢子囊手繪圖';
    getTwFernDrawing(dKey).then((src) => {
      if (!twDrawSlot.isConnected) return;
      if (!src) {
        twDrawSlot.remove();
        return;
      }
      twDrawSlot.innerHTML = `
        <img src="${src}" alt="${esc(dCap)}" class="twfern-drawing-img" />
        <div class="twfern-drawing-cap">✏️ 黑白葉形／孢子囊手繪圖（點擊放大）</div>`;
      twDrawSlot.querySelector('img')?.addEventListener('click', () => openLightbox(src, dCap));
    });
  }

  // v3.14.0: Live 439K HK Official Tree Inventory Query inside Species Detail Page
  root.querySelector('#btn-query-hk-live-trees')?.addEventListener('click', async (ev) => {
    const btn = ev.currentTarget;
    const outEl = root.querySelector('#hk-live-tree-result');
    if (!outEl) return;
    btn.disabled = true;
    const origTxt = btn.textContent;
    btn.textContent = '⏳ 正在聯網查詢全港 53.1 萬棵官方樹庫…';
    outEl.hidden = false;
    outEl.innerHTML = `<div style="font-size:0.82rem; color:var(--ink-3);">⏳ 正在同步查詢漁護署、康文署大型公園、康文署其他場地、路政署及建築署斜坡 CSDI 開放數據…</div>`;
    try {
      const outdoor = state.hkOutdoor || (await getHkOutdoor());
      const res = await querySpeciesInHkTreeApis(detail.sciShort || detail.sci, zhTitle, outdoor?.hydSpecDomain || null);
      if (!outEl.isConnected) return;
      if (!res.totalCount) {
        outEl.innerHTML = `
          <div style="font-size:0.83rem; color:var(--ink-2);">
            未於 5 個政府官方種植樹庫（康文署／漁護署場地／路政署／建築署斜坡）找到 <em>${esc(detail.sciShort || detail.sci)}</em> 的公開登記紀錄（此物種可能主要分佈於天然郊野林地，而非市區／公園／斜坡人工種植樹）。
          </div>`;
      } else {
        const deptPills = (res.depts || []).map((s) =>
          `<span class="badge ${s.count > 0 ? 'badge-both' : 'badge-sz'}">${esc(s.icon)} ${esc(s.label)}：${(s.count || 0).toLocaleString()} 棵${s.error ? ' (逾時)' : ''}</span>`
        ).join('');
        const topPlaces = (res.depts || [])
          .flatMap((d) => (d.places || []).map((p) => ({ ...p, dept: d.dept })))
          .sort((a, b) => b.count - a.count)
          .slice(0, 8);
        outEl.innerHTML = `
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:7px;">
            <strong style="color:var(--primary); font-size:0.9rem;">✅ 查獲 ${res.totalCount.toLocaleString()} 棵香港官方登記實地樹木！</strong>
            <a href="#/map?liveSp=${encodeURIComponent(id)}" class="btn btn-sm btn-primary">🎯 在郊野地圖專注顯示本種位置 →</a>
          </div>
          <div class="pill-bar" style="gap:5px; margin-bottom:7px;">${deptPills}</div>
          ${topPlaces.length ? `
            <div style="font-size:0.8rem; color:var(--ink-2); line-height:1.6;">
              <strong>常見實地賞樹地點：</strong>${topPlaces.map((p) => `${esc(p.loc)} (${p.count})`).join('、')}
            </div>` : ''}
        `;
        // Also upgrade top-right card header map link so either map button opens Single-Species Focus with live results!
        const hdrMapBtn = btn.closest('.hk-tree-loc-card')?.querySelector('a[href^="#/map?sp="]');
        if (hdrMapBtn) hdrMapBtn.setAttribute('href', `#/map?liveSp=${encodeURIComponent(id)}`);
      }
    } catch (err) {
      if (outEl.isConnected) {
        outEl.innerHTML = `<div style="font-size:0.82rem; color:var(--ochre);">📡 查詢失敗（離線或政府 API 暫時繁忙）：${esc(err?.message || err)}</div>`;
      }
    } finally {
      if (btn.isConnected) {
        btn.disabled = false;
        btn.textContent = origTxt;
      }
    }
  });

  // Chinese Vascular Plant 3-Book + Kubitzki (Vols. 1–15) Unified Switcher (in-place tab swap without scroll jump)
  const bindCnKubEvents = (scopeEl) => {
    if (!scopeEl) return;
    scopeEl.querySelector('#cn-flora-tabs')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-cnbook]');
      if (!b) return;
      const bookKey = b.dataset.cnbook;
      scopeEl.querySelectorAll('#cn-flora-tabs [data-cnbook]').forEach((btn) => {
        btn.classList.toggle('active', btn.dataset.cnbook === bookKey);
      });
      scopeEl.querySelectorAll('.cn-flora-pane[data-cnpane]').forEach((pane) => {
        pane.hidden = pane.dataset.cnpane !== bookKey;
      });
    });
    if (vaultOpen) {
      scopeEl.querySelectorAll('.kub-prose-en').forEach((el) => {
        el.addEventListener('dblclick', (ev) => {
          if (ev.target.closest('a, button')) return;
          const w = extractWordAtEvent(ev);
          if (w) openDictModal(w, { mode: 'en' });
        });
      });
    }
  };
  bindCnKubEvents(root.querySelector('.cn-flora-card'));

  // Lazy-hydrate Kubitzki 15-Vol tab into the unified Authority Reference card on first Family/Genus visit after unlock
  if (vaultOpen && (rank === 'family' || rank === 'genus') && !state.kubitzki) {
    getKubitzki()
      .then(() => {
        const hit = lookupKubitzkiForTaxon(rank, id);
        if (!hit) {
          root.querySelector('#kub-lazy-slot')?.remove();
          return;
        }
        const existingCard = root.querySelector('.cn-flora-card');
        if (existingCard && existingCard.isConnected) {
          const tabBar = existingCard.querySelector('#cn-flora-tabs');
          const bodyEl = existingCard.querySelector('.collapsible-body');
          if (tabBar && bodyEl && !tabBar.querySelector('[data-cnbook="kubitzki"]')) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.setAttribute('role', 'tab');
            btn.dataset.cnbook = 'kubitzki';
            btn.className = 'kub-tab-btn';
            btn.innerHTML = `🌍 Kubitzki <span style="opacity:0.75; font-size:0.76em;">Vol.${esc(hit.rec.v)} p.${esc(hit.rec.p)}</span>`;
            tabBar.appendChild(btn);
            const tmp = document.createElement('div');
            tmp.innerHTML = renderKubitzkiPaneHtml(rank, hit, false);
            const pane = tmp.firstElementChild;
            if (pane) {
              bodyEl.appendChild(pane);
              pane.querySelectorAll('.kub-prose-en').forEach((el) => {
                el.addEventListener('dblclick', (ev) => {
                  if (ev.target.closest('a, button')) return;
                  const w = extractWordAtEvent(ev);
                  if (w) openDictModal(w, { mode: 'en' });
                });
              });
            }
            const cntBadge = existingCard.querySelector('[data-cnflora-cnt]');
            if (cntBadge) {
              const totalTabs = tabBar.querySelectorAll('[data-cnbook]').length;
              cntBadge.textContent = `${totalTabs} 書中英對照`;
            }
          }
        } else {
          const slot = root.querySelector('#kub-lazy-slot');
          if (slot && slot.isConnected) {
            slot.outerHTML = renderCnFloraCard(rank, null, hit, regKey);
            const newCard = root.querySelector('.cn-flora-card');
            bindCnKubEvents(newCard);
            const head = newCard?.querySelector('[data-toggle-sec]');
            if (head) {
              head.addEventListener('click', (e) => {
                if (e.target.closest('a, button, input, select, [data-no-toggle]')) return;
                const key = head.dataset.toggleSec;
                const nowCollapsed = toggleSectionCollapsed(key);
                newCard.classList.toggle('is-collapsed', nowCollapsed);
                head.setAttribute('aria-expanded', String(!nowCollapsed));
                const chev = head.querySelector('.collapse-chevron');
                if (chev) chev.textContent = nowCollapsed ? '▸ 展開' : '▾ 收合';
              });
            }
          }
        }
      })
      .catch(() => {
        root.querySelector('#kub-lazy-slot')?.remove();
      });
  }

  root.querySelector('#mode-seg')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-cmode]');
    if (!b) return;
    prefs.compareMode = b.dataset.cmode;
    saveLocal();
    renderDetailView(root, rank, id, params);
  });
  root.querySelector('#layout-seg')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-clayout]');
    if (!b) return;
    prefs.compareLayout = b.dataset.clayout;
    saveLocal();
    renderDetailView(root, rank, id, params);
  });
  root.querySelector('#btn-tap-dict')?.addEventListener('click', () => {
    prefs.tapDict = !prefs.tapDict;
    saveLocal();
    window.dispatchEvent(new CustomEvent('flora:tapdict-changed'));
    showToast(prefs.tapDict ? '📖 已開啟全站單點查詞：點按任何中英文植物詞即可查字典！' : '已關閉單點查詞（仍可隨時反白選字或雙擊查詞）', 2200);
    renderDetailView(root, rank, id, params);
  });

  // Extract clicked English botanical word under pointer (works on desktop & mobile!)
  const extractWordAtEvent = (ev) => {
    const rawSel = (window.getSelection?.()?.toString?.() || '').trim();
    const cleanedSel = rawSel.replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '');
    if (cleanedSel && /^[A-Za-z][A-Za-z\-]{1,35}$/.test(cleanedSel)) return cleanedSel;

    let node = null;
    let offset = 0;
    if (document.caretPositionFromPoint) {
      const pos = document.caretPositionFromPoint(ev.clientX, ev.clientY);
      if (pos) { node = pos.offsetNode; offset = pos.offset; }
    } else if (document.caretRangeFromPoint) {
      const range = document.caretRangeFromPoint(ev.clientX, ev.clientY);
      if (range) { node = range.startContainer; offset = range.startOffset; }
    }
    if (node && node.nodeType === Node.TEXT_NODE) {
      const text = node.textContent || '';
      let s = offset;
      let e = offset;
      while (s > 0 && /[A-Za-z\-]/.test(text[s - 1])) s--;
      while (e < text.length && /[A-Za-z\-]/.test(text[e])) e++;
      const word = text.slice(s, e).replace(/^-+|-+$/g, '');
      if (word.length >= 2) return word;
    }
    // Fallback when clicking directly on a highlighted <mark> token
    const markEl = ev.target?.closest?.('mark.hl');
    if (markEl) {
      const mw = (markEl.textContent || '').trim().split(/\s+/)[0].replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '');
      if (mw.length >= 2) return mw;
    }
    return '';
  };

  if (vaultOpen) {
    root.querySelectorAll('.col-en').forEach((col) => {
      // Always support double-click on any English word to open botanical dictionary
      col.addEventListener('dblclick', (ev) => {
        if (ev.target.closest('a, button')) return;
        const w = extractWordAtEvent(ev);
        if (w) openDictModal(w);
      });
      // Single-tap lookup when 📖 點詞查字典 mode is active (ideal on mobile!)
      if (prefs.tapDict) {
        col.addEventListener('click', (ev) => {
          if (ev.target.closest('a, button')) return;
          const w = extractWordAtEvent(ev);
          if (w) {
            ev.stopPropagation();
            openDictModal(w);
          }
        });
      }
    });
  }

  root.querySelector('#btn-hl-toggle')?.addEventListener('click', () => {
    prefs.highlightTraits = !prefs.highlightTraits;
    saveLocal();
    renderDetailView(root, rank, id, params);
  });
  root.querySelector('#btn-swap-cols')?.addEventListener('click', () => {
    prefs.swapCols = !prefs.swapCols;
    saveLocal();
    renderDetailView(root, rank, id, params);
  });

  root.querySelectorAll('mark.hl[data-tid]').forEach((m) => {
    m.addEventListener('click', (ev) => {
      // When 📖 點詞查字典 is ON inside English column, open dictionary instead of leaving page!
      if (vaultOpen && prefs.tapDict && m.closest('.col-en')) {
        ev.stopPropagation();
        const mw = (m.textContent || '').trim().split(/\s+/)[0].replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '');
        if (mw.length >= 2) {
          openDictModal(mw);
          return;
        }
      }
      const t = state.traitById.get(m.dataset.tid);
      if (t) navigate(`#/traits?sel=${encodeURIComponent(t.id)}&organ=${t.organ}`);
    });
  });

  // Hydrate Latin Etymology & Flower Lore + Mabberley Author Authorities (sync if cached, async lazy-load on first visit)
  const bindEtymClicks = (container) => {
    container?.querySelectorAll('[data-latin-lookup]').forEach((el) => {
      el.addEventListener('click', () => {
        openDictModal(el.dataset.latinLookup, { mode: 'latin' });
      });
    });
    container?.querySelectorAll('[data-mab-lookup]').forEach((el) => {
      el.addEventListener('click', () => {
        openDictModal(el.dataset.mabLookup, { mode: 'mabberley' });
      });
    });
  };
  const etymContainer = root.querySelector('#etymology-body');
  if (etymContainer) {
    if (state.latinDict && state.mabberley) {
      bindEtymClicks(etymContainer);
    } else {
      Promise.all([getLatinDict().catch(() => null), getMabberleyDict().catch(() => null)])
        .then(() => {
          if (!etymContainer.isConnected) return;
          etymContainer.innerHTML = renderLatinEtymologyInner(rank, etymSci, etymFullSci);
          bindEtymClicks(etymContainer);
        })
        .catch(() => {
          if (!etymContainer.isConnected) return;
          etymContainer.innerHTML = `<div style="font-size:0.84rem; color:var(--ink-3);">暫時未能載入拉丁學名詞源庫，請檢查網絡或到「野外紀錄 → 備份與離線包」更新離線資料。</div>`;
        });
    }
  }

  // Hydrate A Dictionary of Bible Plants Card (v3.9.0)
  const bibleContainer = root.querySelector('#bible-card-body');
  const bindBibleCardEvents = (container) => {
    container?.querySelectorAll('[data-dict-jump]').forEach((btn) => {
      btn.addEventListener('click', () => openDictModal(btn.dataset.dictJump, { mode: 'bible' }));
    });
    if (vaultOpen && container) {
      container.querySelectorAll('.bible-text-en').forEach((el) => {
        el.addEventListener('dblclick', (ev) => {
          if (ev.target.closest('a, button')) return;
          const w = extractWordAtEvent(ev);
          if (w) openDictModal(w, { mode: 'en' });
        });
      });
    }
  };
  if (bibleContainer) {
    if (state.latinDict) {
      bindBibleCardEvents(bibleContainer);
    } else {
      getLatinDict()
        .then(() => {
          if (!bibleContainer.isConnected) return;
          const inner = renderBibleCardInner(rank, etymSci, rank === 'family' ? id : '');
          if (!inner) {
            bibleContainer.closest('.bible-card')?.remove();
            return;
          }
          bibleContainer.innerHTML = inner;
          bindBibleCardEvents(bibleContainer);
        })
        .catch(() => {
          bibleContainer.closest('.bible-card')?.remove();
        });
    }
  }

  // Hydrate The Hong Kong Naturalist (1930–1941) Historical Backlinks Card (v3.11.0)
  const hkNatContainer = root.querySelector('#hknat-card-body');
  const bindHkNatCardEvents = (container) => {
    container?.querySelector('#btn-hknat-more-links')?.addEventListener('click', () => {
      container.innerHTML = renderHkNatCardInner(rank, id, true);
    });
  };
  if (hkNatContainer) {
    if (state.hkNaturalist) {
      bindHkNatCardEvents(hkNatContainer);
    } else {
      getHkNaturalist()
        .then(() => {
          if (!hkNatContainer.isConnected) return;
          const hits = lookupHkNaturalistForTaxon(rank, id);
          if (!hits.length) {
            hkNatContainer.closest('.hknat-card')?.remove();
            return;
          }
          const badgeEl = hkNatContainer.closest('.hknat-card')?.querySelector('[data-hknat-count]');
          if (badgeEl) badgeEl.textContent = `${hits.length} 篇歷史文獻`;
          hkNatContainer.innerHTML = renderHkNatCardInner(rank, id, false);
          bindHkNatCardEvents(hkNatContainer);
        })
        .catch(() => {
          hkNatContainer.closest('.hknat-card')?.remove();
        });
    }
  }

  // Hydrate 3 Classic English HK Floras Card (Bentham 1861 · Dunn & Tutcher 1912 · Edie Ferns 1978) (v3.12.0)
  const classicsContainer = root.querySelector('#hkclassics-card-body');
  const bindClassicsEvents = (cardEl) => {
    if (!cardEl) return;
    cardEl.querySelector('#hkclassics-tabs')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-clstab]');
      if (!b) return;
      const target = b.dataset.clstab;
      cardEl.querySelectorAll('[data-clstab]').forEach((btn) => btn.classList.toggle('active', btn.dataset.clstab === target));
      cardEl.querySelectorAll('[data-clspane]').forEach((p) => {
        p.hidden = p.dataset.clspane !== target;
      });
    });
    if (vaultOpen) {
      cardEl.querySelectorAll('.hkclassics-prose').forEach((el) => {
        el.addEventListener('dblclick', (ev) => {
          if (ev.target.closest('a, button')) return;
          const w = extractWordAtEvent(ev);
          if (w) openDictModal(w, { mode: 'en' });
        });
      });
    }
  };
  if (classicsContainer) {
    const cardEl = classicsContainer.closest('.hkclassics-card');
    if (state.hkClassics) {
      bindClassicsEvents(cardEl);
    } else {
      getHkClassics()
        .then(() => {
          if (!classicsContainer.isConnected) return;
          const hits = lookupHkClassicsForTaxon(rank, id);
          if (!hits) {
            cardEl?.remove();
            return;
          }
          const badgeEl = cardEl?.querySelector('[data-classics-count]');
          const availCnt = [hits.edie, hits.kwangtung, hits.bentham].filter(Boolean).length;
          if (badgeEl) badgeEl.textContent = `${availCnt} 部經典收錄`;
          classicsContainer.innerHTML = renderHkClassicsInner(hits, detail, isFernTaxon);
          bindClassicsEvents(cardEl);
        })
        .catch(() => {
          cardEl?.remove();
        });
    }
  }

  // Hydrate Mabberley's Plant-Book (4th ed.) Family/Genus Authority Card
  const mabContainer = root.querySelector('#mab-card-body');
  const bindMabCardClicks = (container) => {
    container?.querySelectorAll('[data-mab-lookup]').forEach((el) => {
      el.addEventListener('click', () => {
        openDictModal(el.dataset.mabLookup, { mode: 'mabberley' });
      });
    });
    if (vaultOpen && container) {
      container.querySelectorAll('.mab-text-en').forEach((el) => {
        el.addEventListener('dblclick', (ev) => {
          if (ev.target.closest('a, button')) return;
          const w = extractWordAtEvent(ev);
          if (w) openDictModal(w, { mode: 'en' });
        });
      });
    }
  };
  if (mabContainer) {
    if (state.mabberley) {
      bindMabCardClicks(mabContainer);
    } else {
      getMabberleyDict()
        .then(() => {
          if (!mabContainer.isConnected) return;
          const inner = renderMabberleyCardInner(rank, detail);
          if (!inner) {
            mabContainer.closest('.mab-card')?.remove();
            return;
          }
          mabContainer.innerHTML = inner;
          bindMabCardClicks(mabContainer);
        })
        .catch(() => {
          if (!mabContainer.isConnected) return;
          mabContainer.innerHTML = `<div style="font-size:0.84rem; color:var(--ink-3);">暫未能載入 Mabberley 科屬大詞典，請確認已更新離線資料包。</div>`;
        });
    }
  }

  const noteEl = root.querySelector('#quick-study-note');
  if (noteEl) {
    let noteTimer = null;
    noteEl.addEventListener('input', () => {
      clearTimeout(noteTimer);
      noteTimer = setTimeout(() => {
        saveTaxonNote(rank, id, noteEl.value);
        showToast('筆記已儲存', 1200);
      }, 550);
    });
  }

  // Mobile-resilient HK Herbarium Illustration loading (Item #3)
  const imgEl = root.querySelector('#illus-img');
  const fallbackEl = root.querySelector('#illus-fallback');
  if (imgEl) {
    imgEl.addEventListener('load', () => {
      imgEl.style.display = 'block';
      if (fallbackEl) fallbackEl.style.display = 'none';
    });
    imgEl.addEventListener('error', () => {
      // Try alternate www.herbarium.gov.hk host once before showing friendly retry card
      if (!imgEl.dataset.retried && imgEl.src.includes('://herbarium.gov.hk/')) {
        imgEl.dataset.retried = '1';
        imgEl.src = imgEl.src.replace('://herbarium.gov.hk/', '://www.herbarium.gov.hk/');
        return;
      }
      imgEl.style.display = 'none';
      if (fallbackEl) fallbackEl.style.display = 'flex';
    });
    imgEl.addEventListener('click', () => openLightbox(imgEl.src, `${zhTitle} ${detail.sci}`));
  }
  root.querySelector('#btn-retry-illus')?.addEventListener('click', () => {
    if (!imgEl || !detail.illus) return;
    delete imgEl.dataset.retried;
    imgEl.style.display = 'block';
    if (fallbackEl) fallbackEl.style.display = 'none';
    const sep = detail.illus.includes('?') ? '&' : '?';
    imgEl.src = `${detail.illus}${sep}_r=${Date.now()}`;
  });

  root.querySelectorAll('[data-lightbox-src]').forEach((img) => {
    img.addEventListener('click', () => openLightbox(img.dataset.lightboxSrc, img.dataset.lightboxCap));
  });

  bindKeyEvents(root);

  root.querySelectorAll('[data-open]').forEach((el) => {
    el.addEventListener('click', (e) => {
      if (e.target.closest('button')) return;
      navigate(el.dataset.open);
    });
  });
  root.querySelectorAll('[data-child-cmp]').forEach((b) => {
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      toggleCompare(b.dataset.childCmp);
      renderDetailView(root, rank, id, params);
    });
  });
}

// ---------------- Phase 3 Item #8: Dual-System Family Comparison Bar ----------------
function renderApgSystemBox(rank, detail, fam) {
  if (rank === 'species' || rank === 'genus') {
    if (!fam && !detail.apgFam) return '';
    const fohkZh = fam ? (taxonDisplayZh(fam) || fam.sci) : '—';
    const fohkSci = fam ? fam.sci : '';
    const apgSci = detail.apgFam || fohkSci;
    const apgZh = detail.apgFamZh || fohkZh;
    const sysLbl = detail.apgSys || 'APG IV';
    const changed = !!detail.apgChanged;

    return `
      <div class="apg-dual-box ${changed ? 'changed' : ''}">
        <div class="apg-dual-col">
          <span class="apg-sys-tag">香港植物誌分科 (FOHK)</span>
          <div>
            ${fam
              ? `<a href="${taxonUrl('family', fam.id)}" style="font-weight:800;">${esc(fohkZh)}</a> <span class="sci-name" style="color:var(--primary); font-size:0.86rem;">${esc(fohkSci)}</span>`
              : `<span>—</span>`}
          </div>
        </div>
        <div class="apg-dual-arrow" aria-hidden="true">${changed ? '🔄' : '＝'}</div>
        <div class="apg-dual-col">
          <span class="apg-sys-tag">國際標準分科 (${esc(sysLbl)})</span>
          <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
            ${apgSci
              ? `<a href="#/browse?apg=${encodeURIComponent(apgSci)}" style="font-weight:800;">${esc(apgZh)}</a> <span class="sci-name" style="color:var(--primary); font-size:0.86rem;">${esc(apgSci)}</span>`
              : `<span>待查證</span>`}
            ${changed
              ? `<span class="badge badge-protected">系統分科有變動</span>`
              : `<span class="badge badge-native">兩系統一致</span>`}
          </div>
        </div>
        <a href="#/browse?rank=apg4" class="btn btn-sm" style="margin-left:auto;">📊 完整對比表</a>
      </div>
    `;
  }

  // Family page
  if (rank === 'family' && detail.apgTargets?.length) {
    const sysLbl = detail.apgSys || 'APG IV';
    const changed = detail.apgStatus && detail.apgStatus !== 'same';
    return `
      <div class="apg-dual-box ${changed ? 'changed' : ''}">
        <div class="apg-dual-col">
          <span class="apg-sys-tag">香港植物誌分科 (FOHK)</span>
          <div><strong>${esc(taxonDisplayZh(detail) || detail.sci)}</strong> <span class="sci-name" style="color:var(--primary);">${esc(detail.sci)}</span></div>
        </div>
        <div class="apg-dual-arrow" aria-hidden="true">${changed ? '🔄' : '＝'}</div>
        <div class="apg-dual-col" style="flex:2;">
          <span class="apg-sys-tag">國際標準對應 (${esc(sysLbl)})</span>
          <div class="pill-bar" style="gap:5px;">
            ${detail.apgTargets.map((t) => `
              <a href="#/browse?apg=${encodeURIComponent(t.apgSci)}" class="example-chip">
                <strong>${esc(t.apgZh)}</strong> <span class="sci-name">${esc(t.apgSci)}</span> (${t.speciesCount}種)
              </a>`).join('')}
            ${changed
              ? `<span class="badge badge-protected">${detail.apgStatus === 'split' ? '依屬拆分' : '整科併入／更名'}</span>`
              : `<span class="badge badge-native">系統一致</span>`}
          </div>
        </div>
        <a href="#/browse?rank=apg4" class="btn btn-sm" style="margin-left:auto;">📊 完整對比表</a>
      </div>
    `;
  }
  return '';
}

// ---------------- Family / Genus Switchable Field Guide Card (with Reference/科屬口訣.txt!) ----------------
function renderTaxonFieldGuideCard(rank, detail, guide, regKey) {
  if (!guide) return '';
  const hasCurated = !!(guide.classicVerse || guide.poem?.length || guide.tagZh);
  const tab = hasCurated ? (state.prefs.familyCardTab || 'mnemonic') : 'auto';
  const rankLbl = rank === 'family' ? '科' : '屬';
  const prof = guide.profile || {};
  const sumEntries = Object.entries(prof.summary || {});

  const childSpIds = rank === 'family'
    ? state.species.filter((s) => s.hk && s.fid === detail.id).map((s) => s.id)
    : state.species.filter((s) => s.hk && s.gid === detail.id).map((s) => s.id);
  const photoDoneCount = childSpIds.filter((sid) => getEffectivePhotoRecord('species', sid).hasAny).length;

  const cKey = regKey('sec_guide');
  const collapsed = isSectionCollapsed(cKey);

  return `
    <section class="field-guide-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="field-guide-head collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}">
        <div>
          <h2 style="margin:0; font-size:1.06rem; color:var(--primary);">🧭 本${rankLbl}野外一般特徵與口訣</h2>
          <span style="font-size:0.78rem; color:var(--ink-3);">香港收錄 ${childSpIds.length} 種 · 📷 已攝影紀錄 ${photoDoneCount} 種</span>
        </div>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-left:auto;">
          ${hasCurated ? `
            <div class="segmented" id="fg-tab-seg" data-no-toggle>
              <button type="button" data-fgtab="mnemonic" class="${tab === 'mnemonic' ? 'active' : ''}">📜 口訣、特徵歌與分辨要點</button>
              <button type="button" data-fgtab="auto" class="${tab === 'auto' ? 'active' : ''}">📊 原誌形態自動歸納</button>
            </div>` : `<span class="badge badge-both">📊 由全港原誌自動歸納</span>`}
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>

      <div class="collapsible-body">
        ${tab === 'mnemonic' && hasCurated ? `
          ${guide.classicVerse ? `
            <div class="fg-classic-verse">
              <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; flex-wrap:wrap; margin-bottom:3px;">
                <strong style="font-size:0.84rem; color:var(--ochre);">📜 經典一句分科口訣</strong>
                <span class="badge badge-sz" style="font-size:0.7rem;">出處：${esc(guide.classicSource || '科屬口訣.txt')}</span>
              </div>
              <div style="font-size:1.05rem; font-weight:800; color:var(--ink); letter-spacing:0.03em;">「${esc(guide.classicVerse)}」</div>
            </div>` : ''}

          ${guide.poem?.length ? `
            <details class="fg-poem-box" ${!guide.tagZh && !guide.keys?.length ? 'open' : ''}>
              <summary style="cursor:pointer; font-weight:700; color:var(--primary); display:flex; align-items:center; justify-content:space-between; gap:8px;">
                <span>🎵 ${esc(guide.poemTitle || taxonDisplayZh(detail))} 特徵歌（${guide.poem.length} 句 · 點擊展開／收合）</span>
                <span class="badge badge-sz" style="font-size:0.7rem;">出處：${esc(guide.poemSource || '科屬口訣.txt')}</span>
              </summary>
              <div class="fg-poem-lines">
                ${guide.poem.map((ln) => `<div>${esc(ln)}</div>`).join('')}
              </div>
              ${guide.extraPoem?.length ? `
                <div style="margin-top:10px; padding-top:8px; border-top:1px dashed var(--border);">
                  <div style="font-weight:700; font-size:0.86rem; color:var(--primary); margin-bottom:4px;">附：${esc(guide.extraPoemTitle)} 特徵歌（FOHK 歸入本科）</div>
                  <div class="fg-poem-lines">${guide.extraPoem.map((ln) => `<div>${esc(ln)}</div>`).join('')}</div>
                </div>` : ''}
            </details>` : ''}

          ${guide.tagZh ? `
            <div class="fg-tagline">
              <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; flex-wrap:wrap;">
                <div style="font-weight:800; font-size:0.96rem; color:var(--primary);">💡 野外速認重點：${esc(guide.tagZh)}</div>
                <span class="badge badge-sz" style="font-size:0.7rem;">核對原誌整理</span>
              </div>
              ${guide.tagEn ? `<div class="sci-name" style="font-size:0.83rem; color:var(--ink-2); margin-top:2px;">${esc(guide.tagEn)}</div>` : ''}
            </div>` : ''}

          ${guide.keys?.length ? `
            <div class="fg-points">
              ${guide.keys.map((k) => `
                <div class="fg-point">
                  <strong>${esc(k.title)}：</strong><span>${esc(k.desc)}</span>
                </div>`).join('')}
            </div>` : ''}

          ${guide.lookalikes ? `
            <div class="fg-lookalike">
              <strong>⚖️ 易混淆${rankLbl}對比：</strong>${esc(guide.lookalikes)}
            </div>` : ''}
        ` : `
          <div style="font-size:0.82rem; color:var(--ink-3); margin-bottom:10px;">
            根據本${rankLbl}於香港收錄之 ${prof.speciesSampled || 0} 種植物原誌（FOHK × FOSZ）自動統計其最常見一般特徵：
          </div>
          ${sumEntries.length ? `
            <div class="quick-id-grid">
              ${sumEntries.map(([fk, arr]) => `
                <div class="quick-id-box">
                  <div class="quick-id-label">${esc(PROFILE_LABELS[fk] || fk)}</div>
                  <div class="pill-bar" style="gap:5px;">
                    ${arr.map((it) => `<span class="qid-pill">${esc(it.label)} <span style="opacity:0.7; font-size:0.74rem;">${it.pct}%</span></span>`).join('')}
                  </div>
                </div>`).join('')}
            </div>` : `<p style="font-size:0.85rem; color:var(--ink-3); margin:0;">本${rankLbl}下暫無足夠形態統計，請參考下方中英原誌描述。</p>`}
        `}
      </div>
    </section>
  `;
}

// ---------------- Species 5-Section Field Quick-ID Card (Collapsible!) ----------------
function renderSpeciesQuickIdCard(detail, photoRec, regKey) {
  const qid = detail.quickId || {};
  const checkedTraits = new Set(photoRec.traits || []);

  const sectionsHtml = QUICK_ID_SCHEMA.map((sec) => {
    const rowsHtml = sec.rows.map((r) => {
      const vals = qid[r.key] || [];
      if (!vals.length) return '';
      return `
        <div class="qid-row">
          <div class="qid-row-key">
            <span>${esc(r.zh)}</span>
            <span class="qid-row-en">${esc(r.en)}</span>
          </div>
          <div class="qid-row-vals">
            ${vals.map((v) => {
              const tKey = `${r.zh}：${v}`;
              const isShot = checkedTraits.has(tKey);
              return `
                <button type="button" class="qid-pill qid-checkable ${isShot ? 'shot-done' : ''}"
                  data-qtrait="${esc(tKey)}" title="${isShot ? '已影此特徵（按此取消）' : '按此標記已影到呢個特徵'}">
                  <span>${isShot ? '✅' : '📷'}</span>
                  <span>${esc(v)}</span>
                </button>`;
            }).join('')}
          </div>
        </div>`;
    }).filter(Boolean).join('');

    if (!rowsHtml) return '';
    return `
      <div class="qid-section">
        <div class="qid-section-head">
          <strong>${esc(sec.sectionEn)}</strong>
          <span>${esc(sec.sectionZh)}</span>
        </div>
        ${rowsHtml}
      </div>`;
  }).filter(Boolean).join('');

  if (!sectionsHtml) return '';

  const cKey = regKey('sec_quickid');
  const collapsed = isSectionCollapsed(cKey);

  return `
    <section class="field-guide-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="field-guide-head collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}">
        <div>
          <h2 style="margin:0; font-size:1.06rem; color:var(--primary);">🌿 野外一眼速認特徵表（Field Quick-ID）</h2>
          <span style="font-size:0.78rem; color:var(--ink-3);">嚴格提取自原誌文本（原文無記載者不臆測）；點擊標籤可標記 📷 已影此特徵。</span>
        </div>
        ${renderCollapseChevron(collapsed)}
      </div>
      <div class="collapsible-body">
        <div class="qid-sections-grid">
          ${sectionsHtml}
        </div>
      </div>
    </section>
  `;
}

// ---------------- 7-Angle Photo Shot Checklist (Collapsible!) ----------------
function renderPhotoChecklistCard(rank, id, photoRec, regKey) {
  const shotSet = new Set(photoRec.shots || []);
  const doneCnt = photoRec.shots.length;
  const totalCnt = PHOTO_SHOTS.length;
  const missingNames = photoRec.missingShots.map((m) => m.zh);

  const cKey = regKey('sec_photo');
  const collapsed = isSectionCollapsed(cKey);

  return `
    <section class="photo-check-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:${collapsed ? '0' : '8px'};">
        <div>
          <strong style="color:var(--primary); font-size:0.95rem;">📷 植物攝影打卡（${doneCnt} / ${totalCnt} 個標準部位已影）</strong>
          <span style="font-size:0.8rem; color:${missingNames.length ? 'var(--ochre)' : 'var(--primary)'}; margin-left:6px;">
            ${missingNames.length ? `⏳ 待補拍：${missingNames.join('、')}` : '🎉 全部 7 個標準部位已拍齊！'}
          </span>
        </div>
        <div class="pill-bar" style="gap:6px; margin-left:auto;">
          <button type="button" id="btn-photo-upload-missing" class="btn btn-sm btn-soft" data-no-toggle>📍 上載實拍相片</button>
          <a href="#/notebook?tab=photos" class="btn btn-sm" data-no-toggle>全部攝影紀錄 →</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>

      <div class="collapsible-body">
        <div class="pill-bar" style="gap:6px;">
          ${PHOTO_SHOTS.map((sh) => {
            const on = shotSet.has(sh.key);
            return `
              <button type="button" class="photo-shot-pill ${on ? 'done' : ''}" data-pshot="${sh.key}">
                <span>${on ? '✅' : sh.icon}</span>
                <span>${sh.zh}</span>
              </button>`;
          }).join('')}
        </div>

        ${photoRec.photos.length ? `
          <div class="sighting-photos-grid" style="margin-top:10px;">
            ${photoRec.photos.slice(0, 6).map((ph) => `
              <img src="${ph.src}" class="map-popup-img" style="width:64px; height:64px;"
                data-lightbox-src="${ph.src}" data-lightbox-cap="${esc(ph.place || ph.date || '實拍相片')}" alt="實拍縮圖" />`).join('')}
          </div>` : ''}
      </div>
    </section>
  `;
}

// ---------------- HK Herbarium Illustration (Mobile-Safe + Collapsible!) ----------------
function renderIllusCard(detail, zhTitle, regKey) {
  const cKey = regKey('sec_illus');
  const collapsed = isSectionCollapsed(cKey);
  return `
    <section class="card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" id="illus-section" data-sec-key="${cKey}" style="margin-top:14px;">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
        <h3 style="margin:0; font-size:0.98rem; color:var(--primary);">🖼️ 香港植物標本室插圖／圖說</h3>
        ${renderCollapseChevron(collapsed)}
      </div>
      <div class="collapsible-body">
        <div class="illus-inner">
          ${detail.illus ? `
            <div style="display:flex; flex-direction:column; gap:8px;">
              <img src="${esc(detail.illus)}" alt="${esc(zhTitle || detail.sci)}" class="illus-thumb" id="illus-img"
                referrerpolicy="no-referrer" decoding="async" />
              <div id="illus-fallback" class="illus-fallback" style="display:none;">
                <span>📡 目前未能載入標本館原圖（可能離線中或網絡受限）</span>
                <div class="pill-bar" style="gap:6px;">
                  <button type="button" id="btn-retry-illus" class="btn btn-sm btn-soft">🔄 重新載入插圖</button>
                  <a href="${esc(detail.illus)}" target="_blank" rel="noopener noreferrer" class="btn btn-sm btn-primary">直接開啟原圖 ↗</a>
                </div>
              </div>
            </div>` : ''}
          <div style="flex:1; min-width:200px;">
            <p style="font-size:0.82rem; color:var(--ink-3); margin:0 0 8px;">有網絡時自動載入香港植物標本室原圖（點擊放大）；離線行山時文字對照不受影響。</p>
            ${detail.illus ? `<p style="margin:0 0 8px;"><a href="${esc(detail.illus)}" target="_blank" rel="noopener noreferrer" class="ext-link-btn">於新分頁開啟標本室原圖 ↗</a></p>` : ''}
            ${detail.illusDesc ? `<p style="font-size:0.86rem; margin:0; line-height:1.6;">${esc(fmtZh(detail.illusDesc))}</p>` : ''}
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------- Personal Sightings & Quick Note (Collapsible!) ----------------
function renderSightingsCard(sightings, savedNote, regKey) {
  const cKey = regKey('sec_sightings');
  const collapsed = isSectionCollapsed(cKey);
  return `
    <section class="card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}" style="margin-top:14px;">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <h3 style="margin:0; font-size:1rem; color:var(--primary);">📍 我的發現地點、相片與學習筆記 (${sightings.length})</h3>
        <div class="pill-bar" style="gap:6px; margin-left:auto;">
          <button type="button" id="btn-add-sighting-2" class="btn btn-sm btn-primary" data-no-toggle>＋ 新增發現地點／相片</button>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>
      <div class="collapsible-body" style="margin-top:10px;">
        ${sightings.length ? `
          <div style="display:grid; gap:10px; margin-bottom:12px;">
            ${sightings.map((sg) => `
              <div style="padding:10px 12px; border:1px solid var(--border); border-radius:8px; background:var(--bg); display:flex; gap:12px; flex-wrap:wrap; align-items:flex-start;">
                ${sg.photos?.[0] ? `<img src="${sg.photos[0]}" class="map-popup-img" data-lightbox-src="${sg.photos[0]}" data-lightbox-cap="${esc(sg.place || sg.date)}" alt="實拍相片" />` : ''}
                <div style="flex:1; min-width:180px;">
                  <div style="font-weight:700;">${esc(sg.place || '未命名地點')} <span style="font-weight:400; font-size:0.82rem; color:var(--ink-3);">${esc(sg.date)}</span></div>
                  ${sg.lat != null ? `<div style="font-size:0.8rem; color:var(--primary);">座標：${sg.lat.toFixed(5)}, ${sg.lng.toFixed(5)}</div>` : ''}
                  ${sg.shots?.length ? `<div class="pill-bar" style="gap:4px; margin:4px 0;">${sg.shots.map((sk) => {
                    const sObj = PHOTO_SHOTS.find((x) => x.key === sk);
                    return sObj ? `<span class="badge badge-native">${sObj.icon} ${sObj.zh}</span>` : '';
                  }).join('')}</div>` : ''}
                  ${sg.note ? `<p style="margin:4px 0 6px; font-size:0.86rem;">${esc(sg.note)}</p>` : ''}
                  <div class="pill-bar" style="gap:6px;">
                    ${sg.lat != null ? `<a href="#/notebook?tab=map&focus=${encodeURIComponent(sg.id)}" class="btn btn-sm btn-soft">🗺️ 在地圖顯示</a>` : ''}
                    ${sg.lat != null ? `<a href="https://www.google.com/maps/search/?api=1&query=${sg.lat},${sg.lng}" target="_blank" rel="noopener" class="btn btn-sm">導航 ↗</a>` : ''}
                    <button type="button" class="btn btn-sm" data-edit-sighting="${esc(sg.id)}">編輯</button>
                  </div>
                </div>
              </div>`).join('')}
          </div>` : `<p style="font-size:0.85rem; color:var(--ink-3); margin:0 0 10px;">未有野外地點紀錄。按右上角可上載相片（自動讀 EXIF GPS 並同步攝影特徵打卡）或於地圖落釘！</p>`}
        <div class="field">
          <label for="quick-study-note">個人速記（自動存於本機）：</label>
          <textarea id="quick-study-note" rows="2" placeholder="寫低你辨認呢種植物嘅口訣或觀察心得…">${esc(savedNote)}</textarea>
        </div>
      </div>
    </section>
  `;
}

function renderMissingHint(lang, extLinks) {
  const c = lang === 'ZH' ? '本地《深圳植物誌》暫無此物種配對中文描述。' : '本地《香港植物誌》暫無此物種英文描述。';
  const iplant = extLinks.find((l) => l.label.includes('iPlant'));
  const cuhk = extLinks.find((l) => l.label.includes('中大'));
  return `<div class="missing-col">${c}<div style="margin-top:6px; display:flex; gap:6px; flex-wrap:wrap; font-style:normal;">
    ${cuhk ? `<a href="${esc(cuhk.url)}" target="_blank" rel="noopener" class="ext-link-btn">${esc(cuhk.label)} ↗</a>` : ''}
    ${iplant ? `<a href="${esc(iplant.url)}" target="_blank" rel="noopener" class="ext-link-btn">植物智 FOC ↗</a>` : ''}
  </div></div>`;
}

function buildHighlightRegexes(traits, lang, focusTraitId) {
  const list = [];
  const ordered = focusTraitId
    ? [...traits.filter((t) => t.id === focusTraitId), ...traits.filter((t) => t.id !== focusTraitId)]
    : traits;
  const seenPat = new Set();
  for (const t of ordered.slice(0, 22)) {
    const raw = lang === 'en' ? t.enRe : t.zhRe;
    if (!raw || seenPat.has(raw)) continue;
    seenPat.add(raw);
    try {
      const rx = new RegExp(raw, lang === 'en' ? 'gi' : 'g');
      list.push({ tid: t.id, zh: t.zh, rx });
    } catch (_) {}
  }
  return list;
}

function highlightText(text, terms, enabled) {
  if (!text) return '';
  if (!enabled || !terms.length) return esc(text);
  const spans = [];
  for (const item of terms) {
    item.rx.lastIndex = 0;
    let m;
    let guard = 0;
    while ((m = item.rx.exec(text)) && guard++ < 15) {
      if (!m[0]) break;
      const s = m.index;
      const e = s + m[0].length;
      if (!spans.some((sp) => !(e <= sp.s || s >= sp.e))) {
        spans.push({ s, e, tid: item.tid, zh: item.zh });
      }
    }
  }
  if (!spans.length) return esc(text);
  spans.sort((a, b) => a.s - b.s);
  let out = '';
  let pos = 0;
  for (const sp of spans) {
    if (sp.s > pos) out += esc(text.slice(pos, sp.s));
    out += `<mark class="hl" data-tid="${esc(sp.tid)}" title="按此查看所有具「${esc(sp.zh)}」嘅香港植物">${esc(text.slice(sp.s, sp.e))}</mark>`;
    pos = sp.e;
  }
  if (pos < text.length) out += esc(text.slice(pos));
  return out;
}

function renderKeysPanel(detail, rank, id, regKey) {
  const hasEn = detail.keyEn?.length > 0;
  const hasZh = detail.keyZh?.length > 0;
  const cKey = regKey('sec_keys');
  const collapsed = isSectionCollapsed(cKey);
  const renderRows = (rows, isZh, prefix) => rows.map((r, i) => `
    <div class="key-row" data-key-step="${prefix}-${esc(r.step.replace(/[ab]$/i, ''))}" data-idx="${i}">
      <span class="key-num">${esc(r.step)}</span>
      <span class="key-desc">${esc(isZh ? fmtZh(r.text) : r.text)}</span>
      <span class="key-target">
        ${r.targetId
          ? `<a href="${taxonUrl(r.targetRank, r.targetId)}" class="btn btn-sm btn-primary">${esc(isZh ? fmtZh(r.to || '前往') : (r.to || 'Open'))} →</a>`
          : r.next
            ? `<button type="button" class="btn btn-sm btn-soft" data-jump-step="${prefix}-${esc(r.next)}">跳至第 ${esc(r.next)} 步 ↓</button>`
            : r.to ? `<span class="badge badge-sz">${esc(isZh ? fmtZh(r.to) : r.to)}</span>` : ''}
      </span>
    </div>`).join('');

  return `
    <section class="key-section collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <h3 style="margin:0; color:var(--primary);">🔑 互動分屬／分種檢索表（Dichotomous Key）</h3>
        <div class="pill-bar" style="gap:6px; margin-left:auto;">
          <a href="#/keys?level=${rank}&id=${encodeURIComponent(id)}" class="btn btn-sm btn-soft" data-no-toggle>🧭 步進檢索專頁 →</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>
      <div class="collapsible-body" style="margin-top:10px;">
        <div class="compare-cols ${hasEn && hasZh ? '' : 'mode-stack'}" style="border:1px solid var(--border); border-radius:10px;">
          ${hasEn ? `<div class="compare-col col-en"><div class="col-lang-tag">FOHK 英文檢索表 (${detail.keyEn.length} 條)</div>${renderRows(detail.keyEn, false, 'en')}</div>` : ''}
          ${hasZh ? `<div class="compare-col col-zh"><div class="col-lang-tag">${detail.zhSrc === 'kfbg' ? 'KFBG 香港蕨類誌中文檢索表' : 'FOSZ 中文檢索表'} (${detail.keyZh.length} 條)</div>${renderRows(detail.keyZh, true, 'zh')}</div>` : ''}
        </div>
      </div>
    </section>
  `;
}

function bindKeyEvents(root) {
  root.querySelectorAll('[data-jump-step]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const targetKey = btn.dataset.jumpStep;
      root.querySelectorAll('.key-row.highlight-step').forEach((x) => x.classList.remove('highlight-step'));
      const hits = root.querySelectorAll(`.key-row[data-key-step="${CSS.escape(targetKey)}"]`);
      hits.forEach((h) => h.classList.add('highlight-step'));
      if (hits[0]) hits[0].scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  });
}

function renderChildrenList(rank, detail, regKey) {
  const hkOnly = state.prefs.hkOnly;
  if (rank === 'family') {
    const seenIds = new Set();
    const gens = [];
    for (const gid of detail.genera || []) {
      const g = state.genById.get(gid);
      if (g && (!hkOnly || g.hk) && !seenIds.has(g.id)) {
        seenIds.add(g.id);
        gens.push(g);
      }
    }
    // When showing China-wide taxa (hkOnly OFF) and unlocked, also include China-only genera linked to this family!
    if (!hkOnly && isVaultUnlocked()) {
      for (const g of state.genera) {
        if (g.fid === detail.id && !seenIds.has(g.id)) {
          seenIds.add(g.id);
          gens.push(g);
        }
      }
    }
    if (!gens.length) return '';
    const cKey = regKey('sec_children');
    const collapsed = isSectionCollapsed(cKey);
    return `
      <section class="card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}" style="margin-top:16px;">
        <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
          style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <h3 style="margin:0; color:var(--primary);">本科收錄之屬（${gens.length} 屬${!hkOnly && isVaultUnlocked() ? ' · 含全國屬' : ''}）</h3>
          ${renderCollapseChevron(collapsed)}
        </div>
        <div class="collapsible-body" style="margin-top:10px;">
          <div class="taxon-grid">
            ${gens.map((g) => `
              <article class="taxon-card" data-open="${taxonUrl('genus', g.id)}">
                <div class="taxon-card-head">
                  <div>
                    <div class="taxon-zh">${esc(taxonDisplayZh(g) || g.sci)}</div>
                    <div class="taxon-sci">${esc(g.sci)}</div>
                  </div>
                  ${g.src === 'cn'
                    ? `<span class="badge badge-sz">🇨🇳 全國屬</span>`
                    : `<span class="badge ${g.src === 'both' ? 'badge-both' : 'badge-hk'}">${g.sCnt} 種</span>`}
                </div>
                ${g.apgDiff && g.apgZh ? `<div class="taxon-meta"><span class="badge badge-protected">APG: ${esc(g.apgZh)}</span></div>` : ''}
              </article>`).join('')}
          </div>
        </div>
      </section>`;
  }
  if (rank === 'genus' && detail.species?.length) {
    const sps = detail.species.map((sid) => state.spById.get(sid)).filter((s) => s && (!hkOnly || s.hk));
    if (!sps.length) return '';
    const cKey = regKey('sec_children');
    const collapsed = isSectionCollapsed(cKey);
    return `
      <section class="card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}" style="margin-top:16px;">
        <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
          style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <h3 style="margin:0; color:var(--primary);">本屬收錄之物種（${sps.length} 種，可按 ⚖️ 並排對比近緣種）</h3>
          ${renderCollapseChevron(collapsed)}
        </div>
        <div class="collapsible-body" style="margin-top:10px;">
          <div class="taxon-grid">
            ${sps.map((s) => {
              const inCmp = isInCompare(s.id);
              const saved = isBookmarked('species', s.id);
              const spSeen = isSeen(s.id);
              const spKnown = isKnown(s.id);
              const pr = getEffectivePhotoRecord('species', s.id);
              const unlocked = isVaultUnlocked();
              return `
                <article class="taxon-card" data-open="${taxonUrl('species', s.id)}">
                  <div class="taxon-card-head">
                    <div>
                      <div class="taxon-zh">${esc(taxonDisplayZh(s) || s.sShort)} ${saved ? '<span title="已收藏">★</span>' : ''} ${spSeen ? '<span title="已見過">✓</span>' : ''} ${spKnown ? '<span class="known-logo" title="已認得">🎓</span>' : ''}</div>
                      <div class="taxon-sci">${esc(s.sShort || s.sci)}</div>
                      ${s.en ? `<div class="taxon-en">${esc(s.en)}</div>` : ''}
                      ${unlocked && s.zhTW ? `<div style="font-size:0.76rem; color:var(--ink-3); margin-top:2px;">🇹🇼 台灣名：${esc(s.zhTW)}</div>` : ''}
                    </div>
                    <span class="badge ${s.src === 'both' ? 'badge-both' : s.src === 'kfbg' ? 'badge-fern' : s.src === 'hktree' ? 'badge-native' : 'badge-hk'}">${s.src === 'both' ? '雙語' : s.src === 'kfbg' ? '蕨類誌' : s.src === 'hktree' ? '觀賞樹' : '香港'}</span>
                  </div>
                  <div class="taxon-actions-row">
                    <button type="button" class="btn btn-sm ${inCmp ? 'btn-ochre' : ''}" data-child-cmp="${s.id}">${inCmp ? '✓ 對比中' : '⚖️ 對比'}</button>
                    ${unlocked && s.isPoison ? `<span class="badge badge-poison">☠️ 有毒</span>` : ''}
                    ${unlocked && s.isHerb ? `<span class="badge badge-herb">🌿 中草藥</span>` : ''}
                    ${spKnown ? `<span class="badge badge-known">🎓 已認得</span>` : ''}
                    ${spSeen ? `<span class="badge badge-both">✓ 已見</span>` : ''}
                    ${pr.hasAny ? `<span class="badge badge-native">📷 ${pr.shots.length}/${PHOTO_SHOTS.length}</span>` : ''}
                  </div>
                </article>`;
            }).join('')}
          </div>
        </div>
      </section>`;
  }
  return '';
}

// ---------------- v3.21.0: Floral Diagrams (Ronse De Craene, 2022) 3-Tier Reference Card ----------------
function renderFloralDiagramCard(rank, detail, resolved, regKey) {
  if (!resolved || !resolved.primaryMonograph) return '';
  const pm = resolved.primaryMonograph;
  const isDefaultOpen = !!resolved.defaultExpanded;
  const collapsed = !isDefaultOpen;
  const diags = (resolved.matchedDiagrams || []).slice(0, 8);
  // Group multi-panel entries sharing the same figure plate (e.g. Fig. 9.15 A & B) so each plate renders ONCE cleanly!
  const groupedPlates = [];
  const plateByImg = new Map();
  for (const entry of diags) {
    const ik = entry.diagram.imgKey;
    if (!plateByImg.has(ik)) {
      const grp = { imgKey: ik, figLabel: entry.diagram.figLabel, caption: entry.diagram.caption, monograph: entry.monograph, items: [] };
      plateByImg.set(ik, grp);
      groupedPlates.push(grp);
    }
    plateByImg.get(ik).items.push(entry.diagram);
  }
  const tbl3 = resolved.symbolTables?.tbl3_1 || { imgKey: '82573tbl3_1', title: 'Table 3.1 · Floral Diagram Symbols (花圖式標準符號圖例)' };

  // Collect concise preview formula(s) to display even when inherited family card is collapsed
  const previewFormulas = [];
  if (resolved.matchLevel !== 'family' && diags[0]?.diagram?.formulas?.length) {
    previewFormulas.push({ lbl: diags[0].diagram.taxon || '實繪花程式', f: diags[0].diagram.formulas[0] });
  }
  for (const m of resolved.monographs || []) {
    if (m.generalFormula && !previewFormulas.some((x) => x.f === m.generalFormula)) {
      previewFormulas.push({ lbl: `${m.family} 通式`, f: m.generalFormula });
    }
  }
  if (!previewFormulas.length && diags[0]?.diagram?.formulas?.length) {
    previewFormulas.push({ lbl: diags[0].diagram.taxon || pm.family, f: diags[0].diagram.formulas[0] });
  }

  return `
    <section class="card fd-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" id="sec-floral-diagram" style="margin-bottom:14px;">
      <div class="collapsible-head" data-fd-toggle="1" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">🌸 花圖式與花程式（Floral Diagram）</h3>
          <span class="badge ${resolved.badgeCls}">${esc(resolved.badge)}</span>
          <span style="font-size:0.78rem; color:var(--ink-3);">${esc(pm.familyTitle || pm.family)} · ${groupedPlates.length} 幅圖版</span>
        </div>
        <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
          <button type="button" class="btn btn-sm btn-soft" data-no-toggle data-fd-sym-tbl="${esc(tbl3.imgKey)}" data-fd-sym-title="${esc(tbl3.title)}" title="查看 Ronse De Craene (2022) Table 3.1 花圖式符號標準對照表">📐 符號圖例 (Table 3.1)</button>
          ${pm.secId ? `<a href="#/botany?sec=${encodeURIComponent(pm.secId)}" class="btn btn-sm" data-no-toggle title="跳轉至植物課堂閱讀原書本章全文">📖 原書全文 →</a>` : ''}
          <span class="collapse-chevron">${collapsed ? '▸ 展開睇花圖式' : '▾ 收合'}</span>
        </div>
      </div>

      ${previewFormulas.length ? `
        <div class="fd-formula-strip">
          ${previewFormulas.slice(0, 2).map((pf) => `
            <div class="fd-formula-chip">
              <span class="fd-formula-lbl">${esc(pf.lbl)}</span>
              <span class="fd-formula-val">${formatFloralFormulaHtml(pf.f)}</span>
            </div>`).join('')}
        </div>` : ''}

      <div class="collapsible-body" style="margin-top:10px;">
        ${resolved.matchLevel === 'family' && rank !== 'family' ? `
          <div style="font-size:0.79rem; color:var(--ink-3); margin-bottom:8px;">
            💡 原書並未單獨繪製本${rank === 'genus' ? '屬' : '種'}，以下提供所屬現代科 <strong>${esc(pm.family)}</strong> 的代表花圖式與通式作為花部結構學習參考。
          </div>` : ''}

        ${groupedPlates.length ? `
          <div class="fd-figure-grid">
            ${groupedPlates.map((plate) => {
              const taxaLabel = plate.items.map((d) => d.taxon).filter(Boolean).join(' · ');
              const capFull = `${plate.figLabel}${taxaLabel ? ` · ${taxaLabel}` : ''} (${plate.monograph.familyTitle || plate.monograph.family})`;
              return `
                <figure class="fd-figure-card">
                  <div class="fd-img-frame" data-fd-img-slot="${esc(plate.imgKey)}" data-fd-cap="${esc(plate.caption || capFull)}">
                    <div class="botany-figure-loading">⏳ 載入高清花圖式…</div>
                  </div>
                  <figcaption class="fd-fig-cap">
                    <div style="font-weight:700; color:var(--primary); font-size:0.86rem; margin-bottom:4px;">
                      ${esc(plate.figLabel)}${plate.items.length === 1 && plate.items[0].taxon ? ` · <em>${esc(plate.items[0].taxon)}</em>` : ''}
                    </div>
                    ${plate.items.map((d) => `
                      <div style="margin-bottom:4px;">
                        ${plate.items.length > 1 && d.taxon ? `<div style="font-size:0.78rem; font-weight:700; color:var(--ink-2);"><em>${esc(d.taxon)}</em></div>` : ''}
                        ${(d.formulas || []).map((f) => `<div class="fd-formula-line is-compact">${formatFloralFormulaHtml(f)}</div>`).join('')}
                      </div>`).join('')}
                    ${plate.caption ? `<div style="font-size:0.76rem; color:var(--ink-3); margin-top:4px; line-height:1.45;">${esc(plate.caption)}</div>` : ''}
                  </figcaption>
                </figure>`;
            }).join('')}
          </div>` : ''}

        ${pm.summary ? `
          <div class="fd-summary-en" style="margin-top:10px; padding:10px 12px; border-radius:var(--radius-sm); background:var(--bg-alt); border:1px solid var(--border); font-size:0.83rem; line-height:1.58; color:var(--ink-2);">
            <div style="font-weight:700; font-size:0.78rem; color:var(--primary); margin-bottom:4px;">📝 原書本科花部構造重點（<em>${esc(pm.familyTitle || pm.family)}</em> · ${esc(pm.order)}）</div>
            ${esc(pm.summary).replace(/\n/g, '<br/><br/>')}
          </div>` : ''}

        <div style="font-size:0.74rem; color:var(--ink-3); margin-top:8px;">
          出處：Louis P. Ronse De Craene, <em>Floral Diagrams: An Aid to Understanding Flower Morphology and Evolution</em> (2nd Ed., Cambridge University Press, 2022) · 點擊任一花圖式可全屏放大。
        </div>
      </div>
    </section>
  `;
}

// ---------------- Botanical Latin Etymology & Flower Lore Card (v3.4.0 + v3.8.0 Mabberley Authors) ----------------
function renderLatinEtymologyCard(rank, sci, fullSci, regKey) {
  if (!sci) return '';
  const cKey = regKey('etymology');
  const collapsed = isSectionCollapsed(cKey);
  const inner = (state.latinDict && state.mabberley)
    ? renderLatinEtymologyInner(rank, sci, fullSci)
    : `<div style="font-size:0.84rem; color:var(--ink-3); padding:6px 0;">⏳ 正在載入拉丁學名詞源、命名人縮寫與花語典故…</div>`;

  return `
    <section class="card etymology-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}" style="margin-bottom:14px;">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">🏛️ 拉丁學名詞源、命名人與花語典故（Latin Etymology）</h3>
          <span class="sci-name" style="font-size:0.86rem; color:var(--ink-2);">${esc(sci)}</span>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <a href="#/glossary?tab=latin&q=${encodeURIComponent(sci.split(/\s+/)[0])}" class="btn btn-sm btn-soft" data-no-toggle>🏛️ 拉丁詞典</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>
      <div class="collapsible-body" id="etymology-body" style="margin-top:10px;">
        ${inner}
      </div>
    </section>
  `;
}

function renderLatinEtymologyInner(rank, sci, fullSci = '') {
  const { parts, lore, loreMatch } = explainLatinName(rank, sci);
  const authorHits = state.mabberley ? lookupMabberleyAuthors(rank, fullSci || sci) : [];
  if (!parts.length && !lore && !authorHits.length) {
    return `<div style="font-size:0.84rem; color:var(--ink-3);">拉丁詞源與命名人參考書暫無此學名的直接收錄。</div>`;
  }

  const partsHtml = parts.map((p) => {
    const e = p.entry;
    if (!e) {
      return `
        <div class="etym-part-item is-missing">
          <div class="etym-part-head">
            <span class="etym-role">${esc(p.role)}</span>
            <button type="button" class="etym-token-btn" data-latin-lookup="${esc(p.token)}" title="按此在拉丁詞源字典搜尋相近詞根">${esc(p.token)} 🔍</button>
          </div>
          ${p.note
            ? `<div class="etym-def-text">${esc(p.note)}</div>`
            : `<div class="etym-missing-note">4 本權威參考書（Names of Plants · Plant Names Simplified · Latin for Gardeners）暫無「<code>${esc(p.token)}</code>」的直接收錄（可能為較罕見地方專名或人名），絕不杜撰猜測。</div>`}
        </div>`;
    }

    return `
      <div class="etym-part-item">
        <div class="etym-part-head">
          <span class="etym-role">${esc(p.role)}</span>
          <button type="button" class="etym-token-btn" data-latin-lookup="${esc(e.t)}" title="按此於拉丁詞源彈窗詳查「${esc(e.t)}」">${esc(p.token)}${e.t.toLowerCase() !== p.token.toLowerCase() ? ` → ${esc(e.t)}` : ''}</button>
          ${e.p ? `<span class="etym-pron" title="發音參考">[${esc(e.p)}]</span>` : ''}
          ${e.v?.length ? `<span class="etym-variants">${esc(e.v.join(', '))}</span>` : ''}
          <div class="pill-bar" style="gap:4px; margin-left:auto;">
            ${(e.defs || []).map((d) => {
              const meta = LATIN_SOURCE_META[d.s] || { label: d.s, badge: 'badge-sz' };
              return `<span class="badge ${meta.badge}" title="${esc(meta.full || d.s)}">${esc(meta.label)}</span>`;
            }).join('')}
          </div>
        </div>
        <div class="etym-defs-list">
          ${(e.defs || []).map((d) => {
            const meta = LATIN_SOURCE_META[d.s] || { label: d.s, badge: 'badge-sz' };
            return `
              <div class="etym-def-text">
                ${e.defs.length > 1 ? `<span class="dict-def-src">${esc(meta.label)}:</span> ` : ''}
                ${esc(d.d)}
              </div>`;
          }).join('')}
        </div>
      </div>`;
  }).join('');

  const loreBadgeText = loreMatch === 'species'
    ? '精準對應本種'
    : loreMatch === 'genus' || loreMatch === 'genus-exact'
      ? `同屬花語（${lore?.sci || ''}）`
      : `同屬相關種（${lore?.sci || ''}）`;

  const loreHtml = lore ? `
    <div class="flower-lore-box">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:6px;">
        <strong style="color:var(--primary); font-size:0.9rem;">🌸 花語與文化典故 · <span class="sci-name">${esc(lore.sci)}</span></strong>
        <div style="display:flex; gap:5px; flex-wrap:wrap;">
          <span class="badge badge-sz">${esc(loreBadgeText)}</span>
          <span class="badge badge-native" title="The Complete Language of Flowers (S. Theresa Dietz)">Language of Flowers</span>
        </div>
      </div>
      ${lore.cn?.length ? `<div style="font-size:0.78rem; color:var(--ink-3); margin-bottom:4px;">英文俗名：${esc(lore.cn.join(' · '))}</div>` : ''}
      ${lore.m ? `<div class="etym-def-text"><strong>花語象徵：</strong>${esc(lore.m)}</div>` : ''}
      ${lore.pw ? `<div class="etym-def-text"><strong>傳統寓意：</strong>${esc(lore.pw)}</div>` : ''}
      ${lore.f ? `<div class="etym-def-text"><strong>民俗與典故：</strong>${esc(lore.f)}</div>` : ''}
    </div>` : '';

  const authorsHtml = authorHits.length ? `
    <div class="mab-author-box">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:6px;">
        <strong style="color:var(--primary); font-size:0.88rem;">👤 學名命名人縮寫解析（Botanical Authorities）</strong>
        <span class="badge badge-direct" title="Mabberley's Plant-Book (4th ed., Authors' Names)">Mabberley 4th ed.</span>
      </div>
      <div style="display:grid; gap:5px;">
        ${authorHits.map(({ token, author }) => `
          <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px; font-size:0.84rem;">
            <button type="button" class="etym-token-btn" data-mab-lookup="${esc(author.a)}" title="於 Mabberley 詞典查閱命名人 ${esc(author.a)}">${esc(token)}${author.a.toLowerCase() !== token.toLowerCase() ? ` (${esc(author.a)})` : ''}</button>
            <span style="color:var(--ink);">${esc(author.n)}</span>
          </div>`).join('')}
      </div>
    </div>` : '';

  return `
    <div class="etym-parts-grid">${partsHtml}</div>
    ${authorsHtml}
    ${loreHtml}
    <div style="margin-top:8px; font-size:0.75rem; color:var(--ink-3);">
      出處：<em>The Names of Plants</em> · <em>Plant Names Simplified</em> · <em>A Portable Latin for Gardeners</em> · <em>The Complete Language of Flowers</em> · <em>Mabberley's Plant-Book (4th ed.)</em>（點擊任一拉丁詞組或命名人可即時深查）
    </div>
  `;
}

// ---------------- v3.8.0 Collapsible Mabberley's Plant-Book (4th ed.) Family/Genus Card ----------------
function _detectMabAbbrevsInText(text) {
  if (!text || !state.mabAbbrevByKey) return [];
  const found = [];
  const seen = new Set();
  const toks = text.match(/\b[A-Za-z]{2,10}\.?/g) || [];
  for (const tk of toks) {
    const low = tk.toLowerCase();
    if (seen.has(low) || low.length < 2) continue;
    const hit = state.mabAbbrevByKey.get(low);
    // Only show genuinely abbreviated tokens (with a dot, or classic uppercase/short botanical symbols)
    if (hit && (tk.includes('.') || (tk.length <= 4 && hit.d.length > tk.length + 2))) {
      seen.add(low);
      found.push(hit);
      if (found.length >= 16) break;
    }
  }
  return found;
}

function renderMabberleyCardInner(rank, detail) {
  const sciHead = (detail.sciShort || detail.sci || '').trim().split(/\s+/)[0];
  const apgFallback = rank === 'family' ? (detail.apgTargets?.[0]?.apgSci || '') : '';
  const hit = lookupMabberleyEntry(sciHead, apgFallback);
  if (!hit || !hit.entry) return '';

  const e = hit.entry;
  const abbrevs = _detectMabAbbrevsInText(e.d);
  return `
    <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:8px;">
      <strong class="sci-name" style="font-size:0.96rem; color:var(--primary);">${esc(e.t)}</strong>
      ${e.fam ? `<button type="button" class="badge badge-sz" data-mab-lookup="${esc(e.fam)}" style="cursor:pointer;" title="按此查閱所屬科">${esc(e.fam)}</button>` : ''}
      ${e.p ? `<span class="badge badge-hk">p.${esc(e.p)}</span>` : ''}
      ${hit.viaApg ? `<span class="badge badge-protected">APG 對應：${esc(hit.viaApg)}</span>` : ''}
    </div>
    <div class="mab-text-en" style="font-size:0.9rem; line-height:1.68; color:var(--ink);">
      ${esc(e.d)}
    </div>
    ${e.eq?.length ? `
      <div style="margin-top:8px; display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
        <span style="font-size:0.8rem; font-weight:700; color:var(--primary);">＝ 異名／歸併目標：</span>
        ${e.eq.map((x) => `<button type="button" class="example-chip" data-mab-lookup="${esc(x)}">${esc(x)} →</button>`).join('')}
      </div>` : ''}
    ${abbrevs.length ? `
      <details class="mab-abbrev-details" style="margin-top:10px;">
        <summary style="cursor:pointer; font-size:0.79rem; font-weight:700; color:var(--ink-2);">🔤 本條目常用英文縮寫速查（${abbrevs.length} 項 · 點擊展開）</summary>
        <div class="pill-bar" style="gap:5px; margin-top:7px;">
          ${abbrevs.map((ab) => `<span class="badge badge-sz" style="font-weight:500;"><strong>${esc(ab.a)}</strong> = ${esc(ab.d)}</span>`).join('')}
        </div>
      </details>` : ''}
    <div style="margin-top:9px; font-size:0.75rem; color:var(--ink-3);">
      出處：<em>Mabberley's Plant-Book: A Portable Dictionary of Plants, their Classification and Uses</em>（4th ed., David J. Mabberley, Cambridge Univ. Press, 2017 · 雙擊英文詞可查植物詞典）
    </div>
  `;
}

function renderMabberleyCard(rank, detail, regKey) {
  const sciHead = (detail.sciShort || detail.sci || '').trim().split(/\s+/)[0];
  if (!sciHead) return '';
  if (state.mabberley) {
    const inner = renderMabberleyCardInner(rank, detail);
    if (!inner) return '';
    const cKey = regKey('sec_mabberley');
    const collapsed = isSectionCollapsed(cKey);
    return `
      <section class="card mab-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
        <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
          style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <h3 style="margin:0; color:var(--primary); font-size:1.02rem;">📘 Mabberley's Plant-Book（4th ed. 權威科屬詞典）</h3>
            <span class="badge badge-both">世界權威英文原著</span>
          </div>
          <div style="display:flex; align-items:center; gap:8px;">
            <a href="#/glossary?tab=mabberley&q=${encodeURIComponent(sciHead)}" class="btn btn-sm btn-soft" data-no-toggle>📘 查全書</a>
            ${renderCollapseChevron(collapsed)}
          </div>
        </div>
        <div class="collapsible-body" id="mab-card-body" style="margin-top:10px;">
          ${inner}
        </div>
      </section>
    `;
  }

  const cKey = regKey('sec_mabberley');
  const collapsed = isSectionCollapsed(cKey);
  return `
    <section class="card mab-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; color:var(--primary); font-size:1.02rem;">📘 Mabberley's Plant-Book（4th ed. 權威科屬詞典）</h3>
          <span class="badge badge-both">世界權威英文原著</span>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <a href="#/glossary?tab=mabberley&q=${encodeURIComponent(sciHead)}" class="btn btn-sm btn-soft" data-no-toggle>📘 查全書</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>
      <div class="collapsible-body" id="mab-card-body" style="margin-top:10px;">
        <div style="font-size:0.84rem; color:var(--ink-3); padding:4px 0;">⏳ 正在載入 Mabberley's Plant-Book 權威條目…</div>
      </div>
    </section>
  `;
}

// ---------------- v3.6.0 Collapsible 《香港觀賞樹木彙編》 Reference Card (Vault-Gated) ----------------
function renderHkTreeCard(rank, info, regKey) {
  if (!info || !info.desc) return '';
  const cKey = regKey('sec_hktree');
  const collapsed = isSectionCollapsed(cKey);
  const rankTag = rank === 'family' ? '科簡介' : rank === 'genus' ? '屬簡介' : '樹種詳情';
  const volLabel = `第 ${info.vol} 冊 p.${info.pages}`;
  const paras = String(info.desc || '').split('\n').map((p) => p.trim()).filter(Boolean);

  return `
    <section class="card hktree-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}" style="margin-bottom:14px; border-left:4px solid var(--primary);">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; color:var(--primary); font-size:1rem;">🌳 香港觀賞樹木彙編 · ${rankTag}</h3>
          <span class="badge badge-native">${esc(volLabel)}</span>
        </div>
        ${renderCollapseChevron(collapsed)}
      </div>

      <div class="collapsible-body" style="margin-top:10px;">
        ${rank === 'species' ? `
          <div class="pill-bar" style="gap:6px; margin-bottom:10px;">
            ${info.habit ? `<span class="badge badge-both">習性：${esc(info.habit)}</span>` : ''}
            ${info.dist ? `<span class="badge badge-sz">分佈：${esc(info.dist)}</span>` : ''}
            ${info.native ? `<span class="badge ${info.native === '是' ? 'badge-native' : 'badge-exotic'}">原生種：${esc(info.native)}</span>` : ''}
            ${(info.locations || []).map((loc) => `<span class="badge badge-direct">📍 ${esc(loc)}</span>`).join('')}
          </div>` : ''}
        <div style="display:grid; gap:8px; font-size:0.9rem; line-height:1.68; color:var(--ink);">
          ${paras.map((p) => `<p style="margin:0;">${esc(p)}</p>`).join('')}
        </div>
        <div style="margin-top:10px; font-size:0.76rem; color:var(--ink-3);">
          出處：《香港觀賞樹木彙編》${esc(volLabel)}（歐陽卓立著 · 香港自然探索學會，由高清內頁離線辨識整理）
        </div>
      </div>
    </section>
  `;
}

// ---------------- v3.7.0 + v3.13.0 Unified Vascular Plant Authority Reference Card (CN 3-Books + Kubitzki Vols. 1–15) ----------------
const CN_BOOK_META = [
  { key: 'flora', short: '📕 科屬誌詳述', full: '《中國維管植物科屬誌》（李德銖主編 · 科學出版社）' },
  { key: 'tree', short: '🌲 生命之樹', full: '《中國維管植物生命之樹》（陳之端等著 · 科學出版社）' },
  { key: 'dict', short: '📖 科屬詞典', full: '《中國維管植物科屬詞典》（李德銖主編 · 科學出版社）' },
];

function renderKubitzkiPaneHtml(rank, kubHit, isDefault) {
  const r = kubHit?.rec;
  if (!r) return '';
  const vm = kubHit.volMeta;
  const paras = String(r.d || '').split('\n\n').map((p) => p.trim()).filter(Boolean);
  const rankEn = rank === 'family' ? 'Family Monograph' : 'Genus Treatment';

  return `
    <div class="cn-flora-pane kub-pane" data-cnpane="kubitzki" ${isDefault ? '' : 'hidden'}>
      <div class="pill-bar" style="gap:6px; margin-bottom:9px;">
        <span class="badge badge-both">Vol. ${esc(r.v)}${vm?.y ? ` (${vm.y})` : ''} · p.${esc(r.p)}</span>
        <span class="badge badge-sz">${rankEn}</span>
        ${r.name ? `<span class="badge badge-hk"><em>${esc(r.name)}</em></span>` : ''}
        ${r.fam && rank === 'genus' ? `<span class="badge badge-native">${esc(r.fam)}</span>` : ''}
        ${r.via ? `<span class="badge badge-protected">對應原書科名：${esc(r.via)}</span>` : ''}
        ${r.au ? `<span class="badge badge-sz">By ${esc(r.au)}</span>` : ''}
      </div>
      <div class="kub-prose-en">
        ${paras.map((p) => `<p>${esc(p)}</p>`).join('')}
      </div>
      ${r.k ? `
        <details class="card" style="margin-top:11px; padding:10px 12px; background:var(--bg);">
          <summary style="cursor:pointer; font-weight:700; font-size:0.84rem; color:var(--primary);">🔑 Kubitzki 英文分屬檢索表（Key to the Genera · 點擊展開）</summary>
          <pre class="cn-key-pre kub-prose-en" style="margin-top:8px; font-family:Georgia, 'Times New Roman', serif;">${esc(r.k)}</pre>
        </details>` : ''}
      <div class="cn-flora-cite">
        出處：<em>The Families and Genera of Vascular Plants</em>, Vol. ${esc(r.v)}${vm ? `: ${esc(vm.t)} (${vm.y})` : ''}（Klaus Kubitzki, ed., Springer），p.${esc(r.p)}（雙擊任一英文植物術語可即時查離線詞典）。
      </div>
    </div>`;
}

function renderCnFloraCard(rank, info, kubHit, regKey) {
  const avail = info ? CN_BOOK_META.filter((b) => info[b.key]?.d) : [];
  const hasKub = !!kubHit?.rec;
  if (!avail.length && !hasKub) return '';

  const cKey = regKey('sec_cnflora');
  const collapsed = isSectionCollapsed(cKey);
  const rankLbl = rank === 'family' ? '科' : '屬';
  const defaultKey = avail.length ? avail[0].key : 'kubitzki';
  const totalCount = avail.length + (hasKub ? 1 : 0);

  const panesHtml = avail.map((b) => {
    const rec = info[b.key];
    const text = fmtZh(rec.d || '');
    const paras = text.split('\n').map((p) => p.trim()).filter(Boolean);
    return `
      <div class="cn-flora-pane" data-cnpane="${b.key}" ${b.key === defaultKey ? '' : 'hidden'}>
        <div class="cn-flora-body">
          ${paras.map((p) => `<p>${esc(p)}</p>`).join('')}
        </div>
        <div class="cn-flora-cite">
          出處：${esc(fmtZh(b.full))}${rec.p ? ` · 第 ${esc(rec.p)} 頁` : ''}（可按頂部「繁／简」即時切換繁簡體）
        </div>
      </div>`;
  }).join('') + (hasKub ? renderKubitzkiPaneHtml(rank, kubHit, defaultKey === 'kubitzki') : '');

  return `
    <section class="card cn-flora-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; color:var(--primary); font-size:1.02rem;">📚 中國維管植物與世界科屬權威參考（${rankLbl}）</h3>
          <span class="badge badge-both" data-cnflora-cnt>${hasKub && avail.length ? `${totalCount} 書中英對照` : hasKub ? 'Kubitzki 英文原著' : `${avail.length} 書收錄`}</span>
          ${info?.apgAlias ? `<span class="badge badge-protected" title="香港植物誌舊科名於現代系統併入此科">APG IV 對應：${esc(info.apgAlias)}</span>` : ''}
        </div>
        ${renderCollapseChevron(collapsed)}
      </div>

      <div class="collapsible-body" style="margin-top:10px;">
        <div class="segmented cn-flora-tabs" id="cn-flora-tabs" role="tablist">
          ${avail.map((b) => `
            <button type="button" role="tab" data-cnbook="${b.key}" class="${b.key === defaultKey ? 'active' : ''}">
              ${b.short}${info[b.key]?.p ? ` <span style="opacity:0.7; font-size:0.76em;">p.${esc(info[b.key].p)}</span>` : ''}
            </button>`).join('')}
          ${hasKub ? `
            <button type="button" role="tab" data-cnbook="kubitzki" class="kub-tab-btn ${defaultKey === 'kubitzki' ? 'active' : ''}">
              🌍 Kubitzki <span style="opacity:0.75; font-size:0.76em;">Vol.${esc(kubHit.rec.v)} p.${esc(kubHit.rec.p)}</span>
            </button>` : ''}
        </div>
        ${panesHtml}
      </div>
    </section>
  `;
}

// ---------------- v3.7.0 Collapsible Chinese Family Genus Key Reference Card (Read-only, Vault-Gated) ----------------
function renderCnGenusKeyCard(floraRec, apgAlias, regKey) {
  if (!floraRec?.k) return '';
  const cKey = regKey('sec_cnkey');
  const collapsed = isSectionCollapsed(cKey);
  const keyText = fmtZh(floraRec.k);
  const lineCount = keyText.split('\n').filter((l) => l.trim()).length;

  return `
    <section class="card cn-key-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}" style="margin-top:14px;">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; color:var(--primary); font-size:1rem;">🔑 中國分屬檢索表（《中國維管植物科屬誌》參考閱讀）</h3>
          <span class="badge badge-sz">${lineCount} 行 · 全國屬級</span>
          ${apgAlias ? `<span class="badge badge-protected">APG IV：${esc(apgAlias)}</span>` : ''}
        </div>
        ${renderCollapseChevron(collapsed)}
      </div>
      <div class="collapsible-body" style="margin-top:10px;">
        <div style="font-size:0.78rem; color:var(--ink-3); margin-bottom:8px;">
          此為《中國維管植物科屬誌》全國分屬檢索表純閱讀參考（原有香港互動檢索表維持獨立不受影響；頂部「繁／简」可即時切換）。
        </div>
        <pre class="cn-key-pre">${esc(keyText)}</pre>
      </div>
    </section>
  `;
}

// ---------------- v3.9.0 Collapsible 《香港有趣植物》 (Vol. 1-2) Ecological Story Card ----------------
function renderHkFunCard(stories, regKey) {
  if (!stories || !stories.length) return '';
  const cKey = regKey('sec_hkfun');
  const collapsed = isSectionCollapsed(cKey);
  const volsText = Array.from(new Set(stories.map((s) => `第 ${s.vol} 冊`))).join('、');

  return `
    <section class="card hkfun-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; color:var(--primary); font-size:1.02rem;">✨ 香港有趣植物（生態與趣味故事）</h3>
          <span class="badge badge-native">${esc(volsText)} · ${stories.length} 篇</span>
        </div>
        ${renderCollapseChevron(collapsed)}
      </div>

      <div class="collapsible-body" style="margin-top:10px;">
        <div style="display:grid; gap:12px;">
          ${stories.map((st) => {
            const paras = String(st.desc || '').split('\n').map((p) => p.trim()).filter(Boolean);
            return `
              <div class="hkfun-story-block">
                <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:7px;">
                  ${st.title ? `<strong style="color:var(--primary); font-size:0.95rem;">${esc(st.title)}</strong>` : ''}
                  ${st.chapter && st.chapter !== st.title ? `<span class="badge badge-sz">單元：${esc(st.chapter)}</span>` : ''}
                  <span class="badge badge-hk">第 ${esc(st.vol)} 冊 p.${esc(st.pages)}</span>
                </div>
                <div style="display:grid; gap:7px; font-size:0.9rem; line-height:1.72; color:var(--ink);">
                  ${paras.map((p) => `<p style="margin:0;">${esc(p)}</p>`).join('')}
                </div>
              </div>`;
          }).join('')}
        </div>
        <div style="margin-top:10px; font-size:0.76rem; color:var(--ink-3);">
          出處：《香港有趣植物》第 1–2 冊（葉國樑著 · 郊野公園之友會／天地圖書，由原書掃描內頁離線辨識整理）
        </div>
      </div>
    </section>
  `;
}

// ---------------- v3.9.0 Collapsible A Dictionary of Bible Plants Card ----------------
function renderBibleCardInner(rank, sci, familyId = '') {
  const hits = lookupBiblePlants(rank, sci, familyId);
  if (!hits.length) return '';
  return `
    <div style="display:grid; gap:10px;">
      ${hits.map(({ entry, matchLabel }) => renderBiblePlantCard(entry, { compact: true, matchLabel, showLocalLinks: false })).join('')}
    </div>
    <div style="margin-top:9px; font-size:0.75rem; color:var(--ink-3);">
      出處：<em>A Dictionary of Bible Plants</em>（Lytton John Musselman, Cambridge Univ. Press, 2012 · 雙擊英文詞可查植物詞典）
    </div>
  `;
}

function renderBibleCard(rank, sci, familyId, regKey) {
  if (!sci && !familyId) return '';
  if (state.latinDict) {
    const inner = renderBibleCardInner(rank, sci, familyId);
    if (!inner) return '';
    const cKey = regKey('sec_bible');
    const collapsed = isSectionCollapsed(cKey);
    return `
      <section class="card bible-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
        <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
          style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <h3 style="margin:0; color:var(--primary); font-size:1.02rem;">✝️ 聖經植物典故（A Dictionary of Bible Plants）</h3>
            <span class="badge badge-ochre-soft">劍橋原著考據</span>
          </div>
          <div style="display:flex; align-items:center; gap:8px;">
            <a href="#/glossary?tab=bible" class="btn btn-sm btn-soft" data-no-toggle>✝️ 全部 87 種</a>
            ${renderCollapseChevron(collapsed)}
          </div>
        </div>
        <div class="collapsible-body" id="bible-card-body" style="margin-top:10px;">
          ${inner}
        </div>
      </section>
    `;
  }

  const cKey = regKey('sec_bible');
  const collapsed = isSectionCollapsed(cKey);
  return `
    <section class="card bible-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; color:var(--primary); font-size:1.02rem;">✝️ 聖經植物典故（A Dictionary of Bible Plants）</h3>
          <span class="badge badge-ochre-soft">劍橋原著考據</span>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <a href="#/glossary?tab=bible" class="btn btn-sm btn-soft" data-no-toggle>✝️ 全部 87 種</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>
      <div class="collapsible-body" id="bible-card-body" style="margin-top:10px;">
        <div style="font-size:0.84rem; color:var(--ink-3); padding:4px 0;">⏳ 正在比對聖經植物典故…</div>
      </div>
    </section>
  `;
}

// ---------------- v3.10.0 Collapsible 《香港有毒植物圖鑑》 (HA TRL 2018) Card ----------------
function renderHkPoisonLangBlock(data, isEn) {
  if (!data) return '';
  const L = isEn
    ? {
        parts: 'POISONOUS PARTS',
        tox: 'TOXICITY',
        mgmt: 'CLINICAL MANAGEMENT',
        trl: 'CASES IN TRL (Hong Kong Local Cases)',
        ident: 'IDENTIFICATION FEATURES',
        med: 'MEDICINAL USES',
        lab: 'LABORATORY ANALYSIS',
        rem: 'REMARK',
      }
    : {
        parts: '有毒部位',
        tox: '毒理（有毒成份・劑量・機理・徵狀・事件）',
        mgmt: '臨床治療',
        trl: '🏥 香港醫管局毒理化驗室本地案例（TRL 案例）',
        ident: '辨認特徵',
        med: '藥用與注意事項',
        lab: '🔬 化驗分析（LC-MS / 毒理檢測）',
        rem: '備註',
      };
  const cls = isEn ? 'poison-en-text' : '';
  return `
    <div class="poison-lang-block ${cls}" style="display:grid; gap:10px;">
      ${data.parts ? `
        <div class="poison-parts-alert">
          <strong>⚠️ ${L.parts}：</strong><span>${esc(data.parts)}</span>
        </div>` : ''}
      ${Array.isArray(data.toxicity) && data.toxicity.length ? `
        <div class="poison-sub-box">
          <div class="poison-sub-title">${L.tox}</div>
          <div style="display:grid; gap:6px;">
            ${data.toxicity.map((t) => `
              <div class="poison-tox-row">
                <strong style="color:var(--ink);">${esc(t.l)}：</strong>
                <span>${esc(t.v)}</span>
              </div>`).join('')}
          </div>
        </div>` : ''}
      ${data.management ? `
        <div class="poison-sub-box">
          <div class="poison-sub-title">${L.mgmt}</div>
          <div>${esc(data.management)}</div>
        </div>` : ''}
      ${data.trl ? `
        <div class="poison-trl-box">
          <div class="poison-sub-title" style="color:#8B2635;">${L.trl}</div>
          <div>${esc(data.trl)}</div>
        </div>` : ''}
      ${data.ident ? `
        <div class="poison-sub-box">
          <div class="poison-sub-title">${L.ident}</div>
          <div>${esc(data.ident)}</div>
        </div>` : ''}
      ${data.medicinal ? `
        <div class="poison-sub-box">
          <div class="poison-sub-title">${L.med}</div>
          <div>${esc(data.medicinal)}</div>
        </div>` : ''}
      ${data.lab ? `
        <div class="poison-sub-box">
          <div class="poison-sub-title">${L.lab}</div>
          <div>${esc(data.lab)}</div>
        </div>` : ''}
      ${data.remark ? `
        <div class="poison-sub-box">
          <div class="poison-sub-title">${L.rem}</div>
          <div>${esc(data.remark)}</div>
        </div>` : ''}
    </div>
  `;
}

function renderHkPoisonCard(info, regKey) {
  const e = info?.entry;
  if (!e) return '';
  const cKey = regKey('sec_hkpoison');
  const collapsed = isSectionCollapsed(cKey);
  const hasZh = !!e.zhData && Object.keys(e.zhData).length > 0;
  const hasEn = !!e.en && Object.keys(e.en).length > 0;
  const defaultMode = hasZh ? 'zh' : 'en';

  return `
    <section class="card poison-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.03rem; color:#9B1C1C;">${e.isFungus ? '🍄 香港有毒野菇（醫管局毒理圖鑑・附錄）' : '☠️ 香港有毒植物（醫管局毒理圖鑑）'}</h3>
          ${e.zhData?.trl || e.en?.trl ? `<span class="badge badge-poison">🏥 含 TRL 本地案例</span>` : ''}
          ${e.zhPage ? `<span class="badge badge-sz">繁中 p.${e.zhPage} · EN p.${e.enPage}</span>` : ''}
        </div>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          ${hasZh && hasEn ? `
            <div class="segmented" data-lang-switch data-no-toggle>
              <button type="button" data-lmode="zh" class="${defaultMode === 'zh' ? 'active' : ''}">繁體中文</button>
              <button type="button" data-lmode="en" class="${defaultMode === 'en' ? 'active' : ''}">English</button>
              <button type="button" data-lmode="both">中英對照</button>
            </div>` : ''}
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>

      <div class="collapsible-body" style="margin-top:10px;">
        ${(e.zhAliases || e.enCommon) ? `
          <div style="font-size:0.83rem; color:var(--ink-2); margin-bottom:10px; display:flex; flex-wrap:wrap; gap:6px 14px;">
            ${e.zhAliases ? `<span><strong>別名：</strong>${esc(e.zhAliases)}</span>` : ''}
            ${e.enCommon ? `<span><strong>英文俗名：</strong>${esc(e.enCommon)}</span>` : ''}
          </div>` : ''}

        ${hasZh ? `<div data-lpane="zh" ${defaultMode === 'zh' ? '' : 'hidden'}>${renderHkPoisonLangBlock(e.zhData, false)}</div>` : ''}
        ${hasEn ? `<div data-lpane="en" ${defaultMode === 'en' ? '' : 'hidden'} style="margin-top:${hasZh ? '12px' : '0'};">${renderHkPoisonLangBlock(e.en, true)}</div>` : ''}

        <div class="medical-disclaimer">
          ${esc(info.disclaimerZh || '免責聲明：本毒理資料整理自醫院管理局毒理學參考化驗室《香港有毒植物圖鑑》（2018），僅供植物辨識與學術參考，不構成醫療建議。')}
        </div>
      </div>
    </section>
  `;
}

// ---------------- v3.10.0 Collapsible 《香港中草藥（第 1–8 冊）》 Card ----------------
const HERB_ZH_FIELDS = [
  ['aliases', '別名'],
  ['habitat', '生長環境'],
  ['prep', '採集加工'],
  ['props', '性味功能'],
  ['indications', '主治用法'],
  ['rx', '方例'],
  ['notes', '附註／成份'],
];

const HERB_EN_FIELDS = [
  ['habitat', 'Habitat'],
  ['prep', 'Preparation'],
  ['chars', 'Characteristics'],
  ['indications', 'Indications'],
  ['rx', 'Prescription'],
  ['notes', 'Notes'],
];

function renderHkHerbCard(info, regKey) {
  const entries = info?.entries || [];
  if (!entries.length) return '';
  const cKey = regKey('sec_hkherb');
  const collapsed = isSectionCollapsed(cKey);
  const volsText = Array.from(new Set(entries.map((e) => `第 ${e.vol} 冊 p.${e.pages}`))).join(' · ');
  const hasEn = entries.some((e) => e.enData && Object.keys(e.enData).length > 0);

  return `
    <section class="card hkherb-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">🌿 香港中草藥（第 1–8 冊）</h3>
          <span class="badge badge-herb">${esc(volsText)}</span>
        </div>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          ${hasEn ? `
            <div class="segmented" data-lang-switch data-no-toggle>
              <button type="button" data-lmode="zh" class="active">繁體中文</button>
              <button type="button" data-lmode="en">English</button>
              <button type="button" data-lmode="both">中英對照</button>
            </div>` : ''}
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>

      <div class="collapsible-body" style="margin-top:10px;">
        <div style="display:grid; gap:14px;">
          ${entries.map((h) => `
            <div class="hkherb-entry-block">
              <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px 10px; margin-bottom:8px;">
                <strong style="color:var(--primary); font-size:0.98rem;">${esc(h.zh || h.sci)}</strong>
                <span class="sci-name" style="font-size:0.86rem; color:var(--ink-2);">${esc(h.sci)}</span>
                <span class="badge badge-sz">第 ${esc(h.vol)} 冊 p.${esc(h.pages)}</span>
              </div>

              <div data-lpane="zh" style="display:grid; gap:7px; font-size:0.9rem; line-height:1.68; color:var(--ink);">
                ${HERB_ZH_FIELDS.map(([fk, flbl]) => h.zhData?.[fk]
                  ? `<div class="herb-field-row"><strong class="herb-field-lbl">${flbl}：</strong><span>${esc(h.zhData[fk])}</span></div>`
                  : ''
                ).join('')}
                ${h.morphZh ? `
                  <div class="herb-morph-box">
                    <strong class="herb-field-lbl">🔍 原書右頁形態簡介：</strong><span>${esc(h.morphZh)}</span>
                  </div>` : ''}
              </div>

              ${h.enData && Object.keys(h.enData).length ? `
                <div data-lpane="en" hidden class="herb-en-text" style="display:grid; gap:6px; font-size:0.88rem; line-height:1.65; color:var(--ink); margin-top:8px; padding-top:8px; border-top:1px dashed var(--border);">
                  ${HERB_EN_FIELDS.map(([fk, flbl]) => h.enData?.[fk]
                    ? `<div class="herb-field-row"><strong class="herb-field-lbl">${flbl}: </strong><span>${esc(h.enData[fk])}</span></div>`
                    : ''
                  ).join('')}
                </div>` : ''}
            </div>
          `).join('')}
        </div>

        <div class="medical-disclaimer">
          ${esc(info.disclaimerZh || '免責聲明：本中草藥資料整理自《香港中草藥》第 1–8 冊（莊兆祥、李甯漢主編，香港商務印書館），僅供植物辨識與傳統文獻參考，切勿自行採藥服用。')}
        </div>
      </div>
    </section>
  `;
}

// ---------------- v3.11.0 The Hong Kong Naturalist (1930–1941) Historical Backlinks Card ----------------
function renderHkNatCardInner(rank, id, showAll = false) {
  const hits = lookupHkNaturalistForTaxon(rank, id);
  if (!hits.length) return '';
  const shown = showAll ? hits : hits.slice(0, 6);
  return `
    <div style="display:grid; gap:8px;">
      ${shown.map(({ art, snip }) => {
        const tm = HKNAT_TOPIC_META[art.tp] || HKNAT_TOPIC_META.general;
        const url = `#/botany?tab=hknat&art=${encodeURIComponent(art.id)}`;
        return `
          <div class="hknat-backlink-item">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px; flex-wrap:wrap;">
              <div style="flex:1; min-width:200px;">
                <a href="${url}" style="font-weight:700; color:var(--primary); font-size:0.92rem; text-decoration:none;">${esc(art.t)}</a>
                <div class="pill-bar" style="gap:5px; margin-top:4px;">
                  <span class="badge badge-hk">${esc(art._issueLabel)} · ${esc(art._issueDate)}</span>
                  <span class="badge ${tm.badge}">${esc(tm.short)}</span>
                  <span class="badge badge-sz">${art.p} pp.</span>
                </div>
              </div>
              <a href="${url}" class="btn btn-sm btn-soft" style="min-height:26px; font-size:0.76rem;">閱讀全文 →</a>
            </div>
            ${snip ? `<p class="hknat-backlink-snip">${esc(snip)}</p>` : ''}
          </div>`;
      }).join('')}
      ${!showAll && hits.length > shown.length ? `
        <div style="text-align:center; padding-top:4px;">
          <button type="button" id="btn-hknat-more-links" class="btn btn-sm btn-soft">展開全部 ${hits.length} 篇相關歷史文獻</button>
        </div>` : ''}
    </div>
    <div style="margin-top:9px; font-size:0.75rem; color:var(--ink-3);">
      出處：<em>The Hong Kong Naturalist</em>（1930–1941，Vols. 1–10 &amp; Supplements，G. A. C. Herklots &amp; A. H. Crook 主編）。點擊文章標題可即時跳轉至全文閱讀器。
    </div>
  `;
}

function renderHkNatCard(rank, id, regKey) {
  if (state.hkNaturalist) {
    const hits = lookupHkNaturalistForTaxon(rank, id);
    if (!hits.length) return '';
    const cKey = regKey('sec_hknat');
    const collapsed = isSectionCollapsed(cKey);
    return `
      <section class="card hknat-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
        <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
          style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">📜 香港自然學家（<em>The Hong Kong Naturalist</em>, 1930–1941）歷史文獻</h3>
            <span class="badge badge-both" data-hknat-count>${hits.length} 篇歷史文獻</span>
          </div>
          <div style="display:flex; align-items:center; gap:8px;">
            <a href="#/botany?tab=hknat" class="btn btn-sm btn-soft" data-no-toggle>📜 瀏覽全刊</a>
            ${renderCollapseChevron(collapsed)}
          </div>
        </div>
        <div class="collapsible-body" id="hknat-card-body" style="margin-top:10px;">
          ${renderHkNatCardInner(rank, id, false)}
        </div>
      </section>
    `;
  }

  // Lazy-hydrate shell on first detail page visit after unlock
  const cKey = regKey('sec_hknat');
  const collapsed = isSectionCollapsed(cKey);
  return `
    <section class="card hknat-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">📜 香港自然學家（<em>The Hong Kong Naturalist</em>, 1930–1941）歷史文獻</h3>
          <span class="badge badge-both" data-hknat-count>載入索引中…</span>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <a href="#/botany?tab=hknat" class="btn btn-sm btn-soft" data-no-toggle>📜 瀏覽全刊</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>
      <div class="collapsible-body" id="hknat-card-body" style="margin-top:10px;">
        <div style="font-size:0.84rem; color:var(--ink-3);">⏳ 正在比對 1930–1941 年《The Hong Kong Naturalist》36 期歷史文獻…</div>
      </div>
    </section>
  `;
}

// ---------------- v3.12.0 Urban Council 《香港樹木彙編》(Thrower) Dedicated Card with Top-Highlighted Bark Box ----------------
function renderHkOmnibusCard(om, regKey) {
  if (!om) return '';
  const cKey = regKey('sec_hkomnibus');
  const collapsed = isSectionCollapsed(cKey);
  const paras = om.paras || [];

  return `
    <section class="card hkomnibus-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">🪵 香港樹木彙編（市政局經典版）</h3>
          <span class="badge badge-native">p.${esc(om.p)}</span>
          ${om.bark ? `<span class="badge badge-ochre-soft">🪵 附樹皮專述</span>` : ''}
          ${om.exotic ? `<span class="badge badge-exotic">* 栽培／引入喬木</span>` : `<span class="badge badge-native">本地原生喬木</span>`}
        </div>
        ${renderCollapseChevron(collapsed)}
      </div>

      <div class="collapsible-body" style="margin-top:10px;">
        <div style="font-size:0.84rem; color:var(--ink-2); margin-bottom:8px;">
          <strong>原書條目：</strong>${esc(om.zh)}${om.famZh ? `（${esc(om.famZh)}）` : ''} · <span class="sci-name">${esc(om.sci)}</span>
        </div>

        ${om.bark ? `
          <div class="bark-highlight-box">
            <div style="font-weight:800; color:#7C4A1B; font-size:0.88rem; margin-bottom:4px;">🪵 樹皮與樹幹特徵（Bark &amp; Trunk）</div>
            <div style="font-size:0.9rem; line-height:1.68; color:var(--ink);">${esc(om.bark)}</div>
          </div>` : ''}

        <div style="display:grid; gap:8px; font-size:0.9rem; line-height:1.7; color:var(--ink);">
          ${paras.map((p) => `<p style="margin:0;">${esc(p)}</p>`).join('')}
        </div>

        <div style="margin-top:10px; font-size:0.76rem; color:var(--ink-3);">
          出處：香港市政局《香港樹木彙編》（杜羅華 S. L. Thrower 著），第 ${esc(om.p)} 頁（由高清原書跨頁離線辨識整理）。
        </div>
      </div>
    </section>
  `;
}

// ---------------- v3.12.0 Unified 3-Book Hong Kong Classic English Floras Card (1861 · 1912 · 1978) ----------------
const EDIE_FIELD_LABELS = [
  ['habit', 'Habit 習性'],
  ['rhizome', 'Rhizome 根狀莖'],
  ['stipes', 'Stipes 葉柄'],
  ['lamina', 'Lamina 葉片'],
  ['sori', 'Sori 孢子囊群'],
  ['dist', 'Distribution 分佈與生境'],
  ['notes', 'Field Recognition 野外辨識評註'],
];

function renderHkClassicsInner(hits, detail, isFernTaxon) {
  const books = [];
  if (hits.edie) books.push({ key: 'edie', label: '🌿 Edie Ferns (1978)', rec: hits.edie });
  if (hits.kwangtung) books.push({ key: 'kwangtung', label: '📜 Dunn & Tutcher (1912)', rec: hits.kwangtung });
  if (hits.bentham) books.push({ key: 'bentham', label: '📜 Bentham (1861)', rec: hits.bentham });
  if (!books.length) return '';

  // Ferns default to Edie 1978; flowering plants default to Bentham 1861 or Dunn & Tutcher 1912
  let defaultKey = books[0].key;
  if (!isFernTaxon) {
    if (hits.bentham) defaultKey = 'bentham';
    else if (hits.kwangtung) defaultKey = 'kwangtung';
  }

  const curSciLow = (detail.sciShort || detail.sci || '').trim().toLowerCase();

  const renderPane = (b) => {
    const r = b.rec;
    const isDiffName = r.sci && curSciLow && r.sci.toLowerCase() !== curSciLow;
    if (b.key === 'edie') {
      const hasStruct = EDIE_FIELD_LABELS.some(([fk]) => r[fk]);
      return `
        <div class="hkclassics-pane" data-clspane="edie" ${b.key === defaultKey ? '' : 'hidden'}>
          <div class="pill-bar" style="gap:6px; margin-bottom:9px;">
            <span class="badge badge-fern">Ferns of Hong Kong (1978) · p.${esc(r.p)}</span>
            ${r.name ? `<span class="badge ${isDiffName ? 'badge-ochre-soft' : 'badge-sz'}">${isDiffName ? '1978 原書舊名：' : '原書條目：'}<em>${esc(r.name)}</em></span>` : ''}
          </div>
          <div class="hkclassics-prose" style="display:grid; gap:7px; font-size:0.89rem; line-height:1.66; color:var(--ink);">
            ${hasStruct
              ? EDIE_FIELD_LABELS.map(([fk, flbl]) => r[fk]
                ? `<div><strong style="color:var(--primary);">${flbl}: </strong><span>${esc(r[fk]).replace(/\n\n/g, '<br/><br/>')}</span></div>`
                : ''
              ).join('')
              : (r.d ? `<p style="margin:0;">${esc(r.d).replace(/\n\n/g, '</p><p style="margin:6px 0 0;">')}</p>` : '')}
          </div>
          ${r.k ? `
            <details class="card" style="margin-top:10px; padding:10px 12px; background:var(--bg);">
              <summary style="cursor:pointer; font-weight:700; font-size:0.84rem; color:var(--primary);">🔑 1978 原書英文檢索表（點擊展開）</summary>
              <pre class="cn-key-pre" style="margin-top:8px; font-family:Georgia, serif;">${esc(r.k)}</pre>
            </details>` : ''}
          <div class="cn-flora-cite">出處：<em>Ferns of Hong Kong</em>（H. H. Edie, Hong Kong University Press, 1978），p.${esc(r.p)}（雙擊英文詞可查離線植物詞典）。</div>
        </div>`;
    }

    if (b.key === 'kwangtung') {
      return `
        <div class="hkclassics-pane" data-clspane="kwangtung" ${b.key === defaultKey ? '' : 'hidden'}>
          <div class="pill-bar" style="gap:6px; margin-bottom:9px;">
            <span class="badge badge-hk">Kew Bull. Add. Ser. X (1912) · p.${esc(r.p)}</span>
            ${r.name ? `<span class="badge ${isDiffName ? 'badge-ochre-soft' : 'badge-sz'}">${isDiffName ? '1912 原書舊名：' : '原書條目：'}<em>${esc(r.name)}</em></span>` : ''}
            ${r.fl ? `<span class="badge badge-both">🌸 Fl. ${esc(r.fl)}</span>` : ''}
            ${r.hkLoc ? `<span class="badge badge-native">📍 含 1912 香港歷史地名</span>` : ''}
          </div>
          ${r.d ? `<div class="hkclassics-prose" style="font-size:0.89rem; line-height:1.68; color:var(--ink); font-family:Georgia, 'Times New Roman', serif;">${esc(r.d).replace(/\n\n/g, '<br/><br/>')}</div>` : ''}
          ${r.k ? `
            <details class="card" style="margin-top:10px; padding:10px 12px; background:var(--bg);">
              <summary style="cursor:pointer; font-weight:700; font-size:0.84rem; color:var(--primary);">🔑 1912 原書英文檢索表（點擊展開）</summary>
              <pre class="cn-key-pre" style="margin-top:8px; font-family:Georgia, serif;">${esc(r.k)}</pre>
            </details>` : ''}
          <div class="cn-flora-cite">出處：<em>Flora of Kwangtung and Hongkong (China)</em>（S. T. Dunn &amp; W. J. Tutcher, Royal Botanic Gardens, Kew, 1912），p.${esc(r.p)}（雙擊英文詞可查離線植物詞典）。</div>
        </div>`;
    }

    // Bentham (1861)
    return `
      <div class="hkclassics-pane" data-clspane="bentham" ${b.key === defaultKey ? '' : 'hidden'}>
        <div class="pill-bar" style="gap:6px; margin-bottom:9px;">
          <span class="badge badge-both">Flora Hongkongensis (1861) · p.${esc(r.p)}</span>
          ${r.name ? `<span class="badge ${isDiffName ? 'badge-ochre-soft' : 'badge-sz'}">${isDiffName ? '1861 原書舊名：' : '原書條目：'}<em>${esc(r.name)}</em></span>` : ''}
        </div>
        ${r.d ? `<div class="hkclassics-prose" style="font-size:0.89rem; line-height:1.7; color:var(--ink); font-family:Georgia, 'Times New Roman', serif;">${esc(r.d).replace(/\n\n/g, '<br/><br/>')}</div>` : ''}
        <div class="cn-flora-cite">出處：<em>Flora Hongkongensis: A Description of the Flowering Plants and Ferns of the Island of Hongkong</em>（George Bentham, Lovell Reeve, London, 1861），p.${esc(r.p)}（雙擊英文詞可查離線植物詞典）。</div>
      </div>`;
  };

  return `
    ${books.length > 1 ? `
      <div class="segmented cn-flora-tabs" id="hkclassics-tabs" style="margin-bottom:11px;">
        ${books.map((b) => `<button type="button" data-clstab="${b.key}" class="${b.key === defaultKey ? 'active' : ''}">${esc(b.label)}</button>`).join('')}
      </div>` : ''}
    ${books.map(renderPane).join('')}
  `;
}

function renderHkClassicsCard(rank, id, detail, isFernTaxon, regKey) {
  if (state.hkClassics) {
    const hits = lookupHkClassicsForTaxon(rank, id);
    if (!hits) return '';
    const availCnt = [hits.edie, hits.kwangtung, hits.bentham].filter(Boolean).length;
    const cKey = regKey('sec_hkclassics');
    const collapsed = isSectionCollapsed(cKey);
    return `
      <section class="card hkclassics-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
        <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
          style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">🏛️ 香港經典英文植物誌（1861 · 1912 · 1978）</h3>
            <span class="badge badge-both" data-classics-count>${availCnt} 部經典收錄</span>
          </div>
          ${renderCollapseChevron(collapsed)}
        </div>
        <div class="collapsible-body" id="hkclassics-card-body" style="margin-top:10px;">
          ${renderHkClassicsInner(hits, detail, isFernTaxon)}
        </div>
      </section>
    `;
  }

  const cKey = regKey('sec_hkclassics');
  const collapsed = isSectionCollapsed(cKey);
  return `
    <section class="card hkclassics-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">🏛️ 香港經典英文植物誌（1861 · 1912 · 1978）</h3>
          <span class="badge badge-both" data-classics-count>載入索引中…</span>
        </div>
        ${renderCollapseChevron(collapsed)}
      </div>
      <div class="collapsible-body" id="hkclassics-card-body" style="margin-top:10px;">
        <div style="font-size:0.84rem; color:var(--ink-3);">⏳ 正在比對 Bentham (1861) · Dunn &amp; Tutcher (1912) · Edie Ferns (1978)…</div>
      </div>
    </section>
  `;
}

// ---------------- v3.14.0 + v3.15.0: HK Real-World Tree & Eco-River Locations Card ----------------
function renderHkTreeLocationsCard(spId, detail, regKey) {
  const twList = getTreeWalkPanelsForSpecies(spId);
  const ovtList = getOvtTreesForSpecies(spId);
  const ecoRivers = getEcoRiversForSpecies(spId);
  const dsdTrees = getDsdTreesForSpecies(spId);
  const ceddTrees = getCeddTreesForSpecies(spId);
  const afcdOtherTrees = getAfcdOtherTreesForSpecies(spId);
  const haLargeTrees = getHaLargeTreesForSpecies(spId);
  const pt = String(detail.plantType || '');
  const isWoodyLike =
    /喬木|灌木|樹|棕|竹|裸子|木本/.test(pt)
    || detail.src === 'hktree'
    || detail.src === 'hkomni'
    || !!detail.hkTree
    || !!detail.hkOmnibus;

  const hasAnyOffline = twList.length || ovtList.length || ecoRivers.length || dsdTrees || ceddTrees || afcdOtherTrees || haLargeTrees;
  if (!hasAnyOffline && !isWoodyLike) return '';

  const cKey = regKey('sec_hktreeloc');
  const collapsed = isSectionCollapsed(cKey);
  const badges = [];
  if (twList.length) badges.push(`<span class="badge badge-native">🌳 樹木研習徑 ${twList.length} 處</span>`);
  if (ovtList.length) badges.push(`<span class="badge badge-ochre-soft">🏛️ 古樹名木 ${ovtList.length} 棵</span>`);
  if (ecoRivers.length) badges.push(`<span class="badge badge-both">🏞️ 生態河道 ${ecoRivers.length} 條</span>`);
  if (afcdOtherTrees?.cnt) badges.push(`<span class="badge badge-native">🌲 漁護郊野場地 ${afcdOtherTrees.cnt} 棵</span>`);
  if (haLargeTrees?.cnt) badges.push(`<span class="badge badge-ochre-soft">🏢 房委會屋邨大樹 ${haLargeTrees.cnt} 棵</span>`);
  if (dsdTrees?.cnt) badges.push(`<span class="badge badge-hk">🌊 渠務署樹 ${dsdTrees.cnt} 棵</span>`);
  if (ceddTrees?.cnt) badges.push(`<span class="badge badge-sz">🏗️ 土拓署樹 ${ceddTrees.cnt} 棵</span>`);
  if (!badges.length) badges.push(`<span class="badge badge-sz">🌲 支援聯網查 53.1 萬棵樹庫</span>`);

  return `
    <section class="card hk-tree-loc-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:var(--primary);">🌳 香港實地賞樹與野外分佈位置（離線名錄 · 官方樹庫）</h3>
          ${badges.join('')}
        </div>
        <div class="pill-bar" style="gap:6px; margin-left:auto;">
          ${hasAnyOffline ? `<a href="#/map?sp=${encodeURIComponent(spId)}" class="btn btn-sm btn-soft" data-no-toggle>🗺️ 在郊野地圖顯示</a>` : ''}
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>

      <div class="collapsible-body" style="margin-top:10px;">
        ${twList.length ? `
          <div style="margin-bottom:10px;">
            <div style="font-weight:700; font-size:0.86rem; color:var(--primary);">🌳 漁護署郊野公園樹木研習徑解說牌（離線即睇 · 共 ${twList.length} 處）</div>
            <div class="hk-tree-loc-grid">
              ${twList.slice(0, 10).map((tw) => `
                <a href="#/map?layer=treewalks&id=${encodeURIComponent(tw.id)}" class="hk-tree-loc-item">
                  <strong style="font-size:0.85rem; color:var(--primary);">${esc(tw.walk || '樹木研習徑')}${tw.no ? ` #${esc(tw.no)}` : ''}</strong>
                  <span style="font-size:0.76rem; color:var(--ink-3);">📍 ${tw.lat.toFixed(4)}, ${tw.lng.toFixed(4)} · 點擊跳轉地圖定位 →</span>
                </a>`).join('')}
            </div>
            ${twList.length > 10 ? `<div style="font-size:0.77rem; color:var(--ink-3); margin-top:5px;">尚有 ${twList.length - 10} 處，請按右上角「🗺️ 在郊野地圖顯示」瀏覽全部。</div>` : ''}
          </div>` : ''}

        ${ovtList.length ? `
          <div style="margin-bottom:10px;">
            <div style="font-weight:700; font-size:0.86rem; color:#B45309;">🏛️ 發展局古樹名木及石牆樹（離線即睇 · 共 ${ovtList.length} 棵）</div>
            <div class="hk-tree-loc-grid">
              ${ovtList.slice(0, 8).map((ov) => `
                <a href="#/map?layer=ovt&id=${encodeURIComponent(ov.id)}" class="hk-tree-loc-item">
                  <strong style="font-size:0.84rem; color:#B45309;">🏛️ ${esc(ov.no || ov.id)}</strong>
                  <span style="font-size:0.78rem; color:var(--ink-2);">${esc(ov.loc || '香港')}</span>
                </a>`).join('')}
            </div>
            ${ovtList.length > 8 ? `<div style="font-size:0.77rem; color:var(--ink-3); margin-top:5px;">尚有 ${ovtList.length - 8} 棵古樹名木，請按右上角「🗺️ 在郊野地圖顯示」一次過在地圖查看。</div>` : ''}
          </div>` : ''}

        ${ecoRivers.length ? `
          <div style="margin-bottom:10px;">
            <div style="font-weight:700; font-size:0.86rem; color:#0369A1;">🏞️ 渠務署《識河惜生態》河道實地調查紀錄（離線即睇 · 共 ${ecoRivers.length} 條河道）</div>
            <div class="hk-tree-loc-grid">
              ${ecoRivers.slice(0, 12).map((rv) => `
                <a href="#/map?layer=dsd_eco_rivers&id=${encodeURIComponent(rv.id)}" class="hk-tree-loc-item">
                  <strong style="font-size:0.84rem; color:#0369A1;">🏞️ ${esc(rv.name)}</strong>
                  <span style="font-size:0.76rem; color:var(--ink-3);">${esc(rv.dist || '香港')}${rv.yr ? ` · 調查年份 ${esc(rv.yr)}` : ''} · 跳轉地圖 →</span>
                </a>`).join('')}
            </div>
            ${ecoRivers.length > 12 ? `<div style="font-size:0.77rem; color:var(--ink-3); margin-top:5px;">尚有 ${ecoRivers.length - 12} 條河道，請按右上角「🗺️ 在郊野地圖顯示」一次過定位全部河道。</div>` : ''}
          </div>` : ''}

        ${(afcdOtherTrees?.cnt || haLargeTrees?.cnt || dsdTrees?.cnt || ceddTrees?.cnt) ? `
          <div style="margin-bottom:10px;">
            <div style="font-weight:700; font-size:0.86rem; color:#0891B2;">
              🌳 各政府部門離線登記實地樹木（${[
                afcdOtherTrees?.cnt ? `漁護署郊野場地 ${afcdOtherTrees.cnt} 棵` : '',
                haLargeTrees?.cnt ? `房委會屋邨大樹 ${haLargeTrees.cnt} 棵` : '',
                dsdTrees?.cnt ? `渠務署 ${dsdTrees.cnt} 棵` : '',
                ceddTrees?.cnt ? `土拓署 ${ceddTrees.cnt} 棵` : '',
              ].filter(Boolean).join(' · ')}）
            </div>
            <div class="pill-bar" style="gap:6px; margin-top:6px;">
              ${(afcdOtherTrees?.locs || []).map((l) => `
                <a href="#/map?layer=afcd_other_trees&id=${encodeURIComponent(l.id)}" class="river-flora-chip">
                  <strong>🌲 ${esc(l.loc)}</strong><em>(${l.cnt} 棵)</em>
                </a>`).join('')}
              ${(haLargeTrees?.locs || []).map((l) => `
                <a href="#/map?layer=ha_large_trees&id=${encodeURIComponent(l.id)}" class="river-flora-chip">
                  <strong>🏢 ${esc(l.loc)}</strong><em>(${l.cnt} 棵大樹)</em>
                </a>`).join('')}
              ${(dsdTrees?.locs || []).map((l) => `
                <a href="#/map?layer=dsd_trees&id=${encodeURIComponent(l.id)}" class="river-flora-chip">
                  <strong>🌊 ${esc(l.loc)}</strong><em>(${l.cnt} 棵)</em>
                </a>`).join('')}
              ${ceddTrees?.cnt ? `
                <a href="#/map?layer=cedd_trees&id=${encodeURIComponent(ceddTrees.firstId)}" class="river-flora-chip">
                  <strong>🏗️ 土拓署設施</strong><em>(${ceddTrees.cnt} 棵)</em>
                </a>` : ''}
            </div>
          </div>` : ''}

        ${isWoodyLike || twList.length || ovtList.length || afcdOtherTrees?.cnt || haLargeTrees?.cnt || dsdTrees?.cnt || ceddTrees?.cnt ? `
        <div class="hk-tree-live-box">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <div style="font-size:0.82rem; color:var(--ink-2);">
              <strong>🌲 全港 53.1 萬棵政府官方樹木庫實時搜尋（5 大部門）</strong><br/>
              <span style="font-size:0.76rem; color:var(--ink-3);">即時聯網查詢康文署大型公園 (29,874) · 康文署其他場地 (99,420) · 漁護署主要郊野場地 (7,168) · 路政署路旁樹木 (302,009) · 建築署人造斜坡 (92,180)</span>
            </div>
            <button type="button" id="btn-query-hk-live-trees" class="btn btn-sm btn-primary">📍 聯網查全港實地種植分佈</button>
          </div>
          <div id="hk-live-tree-result" hidden style="margin-top:9px; padding-top:9px; border-top:1px solid var(--border);"></div>
        </div>` : ''}
      </div>
    </section>
  `;
}

// ---------------- v3.16.0: Taiwan Fern Guides (Guo Cheng-Meng Vol. 1 & 2) Card ----------------
const TW_REDLIST_LABEL = {
  CR: '嚴重瀕臨滅絕 (CR)',
  EN: '瀕危 (EN)',
  VU: '易危 (VU)',
  NT: '接近受脅 (NT)',
  RE: '區域滅絕 (RE)',
  DD: '資料缺乏 (DD)',
};

const TW_ECO_FIELDS = [
  ['alt', '🏔️ 海拔'],
  ['zone', '🌦️ 生態帶'],
  ['terrain', '⛰️ 地形'],
  ['habitat', '🪵 棲息地'],
  ['habit', '🌿 習性'],
  ['freq', '📊 頻度'],
];

function renderTwFernCard(rank, info, detail, regKey) {
  if (!info) return '';
  const cKey = regKey('sec_twfern');
  const collapsed = isSectionCollapsed(cKey);
  const volLabel = info.vol === 2 ? '第 2 冊・進階珍稀篇' : '第 1 冊・基礎常見篇';

  if (rank === 'family') {
    return `
      <section class="card twfern-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
        <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
          style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <h3 style="margin:0; font-size:1.02rem; color:#0F766E;">🇹🇼 台灣《蕨類圖鑑》科總論（郭城孟）</h3>
            <span class="badge badge-twfern">${esc(volLabel)} · p.${esc(info.page)}</span>
          </div>
          ${renderCollapseChevron(collapsed)}
        </div>
        <div class="collapsible-body" style="margin-top:10px;">
          <div class="twfern-sec-row">${esc(info.desc || '')}</div>
          <div style="margin-top:7px; font-size:0.75rem; color:var(--ink-3);">
            出處：郭城孟《蕨類圖鑑：台灣三百多種蕨類生態圖鑑》／《蕨類圖鑑2：進階珍稀篇》（遠流出版）
          </div>
        </div>
      </section>
    `;
  }

  const eco = info.eco || {};
  const ecoItems = TW_ECO_FIELDS.filter(([k]) => eco[k]);
  const hasDraw = !!info.drawKey;
  const drawCap = `${info.zhTW || detail.sci} (${info.sci || detail.sci}) — 郭城孟《蕨類圖鑑》第 ${info.vol} 冊 p.${info.page}`;
  const rlText = info.redList ? (TW_REDLIST_LABEL[info.redList] || info.redList) : '';

  return `
    <section class="card twfern-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:7px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:#0F766E;">🇹🇼 台灣《蕨類圖鑑》（郭城孟 1–2 冊）</h3>
          <span class="badge badge-twfern">${esc(volLabel)} · p.${esc(info.page)}</span>
          ${info.group ? `<span class="badge badge-sz">${esc(info.group)}</span>` : ''}
          ${rlText ? `<span class="badge badge-redlist">🔴 台灣紅皮書：${esc(rlText)}</span>` : ''}
          ${detail.isHK ? `<span class="badge badge-native">🇭🇰×🇹🇼 港台共有</span>` : `<span class="badge badge-exotic">🇹🇼 台灣蕨類專載</span>`}
        </div>
        <div class="pill-bar" style="gap:6px; margin-left:auto;">
          <a href="#/browse?twfern=1" class="btn btn-sm btn-soft" data-no-toggle>🇹🇼 瀏覽全部台灣蕨類</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>

      <div class="collapsible-body" style="margin-top:11px;">
        ${(ecoItems.length || hasDraw) ? `
          <div class="twfern-top-grid ${hasDraw ? '' : 'no-drawing'}">
            ${ecoItems.length ? `
              <div class="twfern-eco-grid">
                ${ecoItems.map(([k, lbl]) => `
                  <div class="twfern-eco-item">
                    <span class="twfern-eco-lbl">${lbl}</span>
                    <span>${esc(eco[k])}</span>
                  </div>`).join('')}
              </div>` : '<div></div>'}
            ${hasDraw ? `
              <div class="twfern-drawing-box" id="twfern-drawing-slot" data-draw-key="${esc(info.drawKey)}" data-draw-cap="${esc(drawCap)}">
                <div style="padding:18px 8px; font-size:0.78rem; color:#6B7280;">⏳ 載入黑白葉形／孢子囊手繪圖…</div>
              </div>` : ''}
          </div>` : ''}

        <div class="twfern-body-grid">
          ${info.features ? `<div class="twfern-sec-row"><span class="twfern-sec-lbl">● 特徵：</span>${esc(info.features)}</div>` : ''}
          ${info.habit ? `<div class="twfern-sec-row"><span class="twfern-sec-lbl">● 習性：</span>${esc(info.habit)}</div>` : ''}
          ${info.dist ? `<div class="twfern-sec-row"><span class="twfern-sec-lbl">● 分布：</span>${esc(info.dist)}</div>` : ''}
          ${info.note ? `<div class="twfern-note-box"><strong style="color:#0F766E;">【附註・相似種對比】</strong><br/>${esc(info.note)}</div>` : ''}
          ${info.captions ? `<div style="font-size:0.79rem; color:var(--ink-3); padding:2px 4px;">📷 原書圖說：${esc(info.captions)}</div>` : ''}
        </div>

        <div style="margin-top:9px; font-size:0.75rem; color:var(--ink-3); display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;">
          <span>原書名稱：<strong>${esc(info.zhTW || '')}</strong> · <em>${esc(info.sci || '')}</em>${info.famZh ? `（${esc(info.famZh)} ${esc(info.famSci || '')}）` : ''}</span>
          <span>出處：郭城孟《蕨類圖鑑 1–2 冊》（遠流出版）</span>
        </div>
      </div>
    </section>
  `;
}

// =========================================================================
// v3.18.0: AFCD Checklist of Insects of Hong Kong (2nd Ed., 2025) Card
// =========================================================================
const ORDER_ICON = {
  LEPI: '🦋',
  HEMI: '🪲',
  COLE: '🐞',
  DIPT: '🦟',
  HYME: '🐝',
  ORTH: '🦗',
  THYS: '🐛',
  ISOP: '🐜',
  PHAS: '🌿',
  BLAT: '🪳',
  MANT: '🦗',
};

function renderInsectEnemyListHtml(enemies) {
  if (!enemies || !enemies.length) return '';
  return `
    <div style="font-weight:700; color:#15803D; margin-bottom:2px;">🛡️ 已知捕食／寄生天敵（共 ${enemies.length} 種 · AFCD 天敵名錄）：</div>
    ${enemies.map((e) => `
      <div style="display:flex; flex-wrap:wrap; gap:5px; align-items:baseline; line-height:1.45;">
        <strong>${esc(e.zh || e.sci)}</strong>
        ${e.zh ? `<span class="sci-name" style="color:var(--ink-2);">${esc(e.sci)}</span>` : ''}
        ${e.en ? `<span style="color:var(--ink-3);">(${esc(e.en)})</span>` : ''}
        <span class="badge badge-sz" style="font-size:0.7rem;">${esc(e.famZh || e.fam || e.ordZh || e.ord)}</span>
      </div>
    `).join('')}
  `;
}

function renderSingleInsectRowHtml(ins, extraPart = '') {
  const icon = ins.bf ? '🦋' : (ins.ord === 'LEPI' ? '🌙' : (ORDER_ICON[ins.ord] || '🐛'));
  const hasEnemies = ins.enemies && ins.enemies.length > 0;
  const famLabel = ins.famZh ? `${ins.famZh} ${ins.fam}` : (ins.fam || ins.ordZh || ins.ord);
  return `
    <div class="insect-row ${ins.bf ? 'is-bf' : ''}">
      <div class="insect-row-head">
        <div>
          <div class="insect-name-zh">${icon} ${esc(ins.zh || ins.sci)}</div>
          ${ins.zh ? `<div class="insect-name-sci">${esc(ins.sci)}${ins.auth ? ` <span style="font-style:normal; opacity:0.72; font-size:0.73rem;">${esc(ins.auth)}</span>` : ''}</div>` : (ins.auth ? `<div class="insect-name-en">${esc(ins.auth)}</div>` : '')}
          ${ins.en ? `<div class="insect-name-en">${esc(ins.en)}</div>` : ''}
        </div>
        <span class="badge ${ins.bf ? 'badge-butterfly' : 'badge-sz'}" style="font-size:0.71rem; flex-shrink:0;">${esc(famLabel)}</span>
      </div>
      ${extraPart ? `<div style="font-size:0.76rem; color:#9A3412; font-weight:600;">📦 製品部位：${esc(extraPart)}</div>` : ''}
      <div class="insect-row-actions">
        ${ins.ordZh ? `<span class="badge badge-sz" style="font-size:0.7rem;">${esc(ins.ordZh)}</span>` : ''}
        ${hasEnemies ? `<button type="button" class="btn btn-sm btn-soft" data-toggle-enemies="${ins.id}" style="min-height:22px; padding:1px 7px; font-size:0.72rem;">🛡️ 天敵 (${ins.enemies.length})</button>` : ''}
        <a href="#/browse?insect=${ins.id}" class="btn btn-sm" style="min-height:22px; padding:1px 7px; font-size:0.72rem;">🔍 查其他寄主</a>
      </div>
      ${hasEnemies ? `<div class="insect-enemies-box" data-enemies-box="${ins.id}" hidden>${renderInsectEnemyListHtml(ins.enemies)}</div>` : ''}
    </div>
  `;
}

function renderHkInsectsCard(rank, info, detail, regKey) {
  if (!info) return '';

  // Case 1: Species has 0 direct species-level records, but parent genus has Genus sp. records
  if (!info.hasDirect && rank === 'species' && info.genusSpCount > 0) {
    return `
      <div class="insects-genus-hint" id="sec-hk-insects" style="margin-bottom:14px;">
        <span>💡 本種暫無獨立種級紀錄，但所屬 <strong>${esc(info.genusZh || info.genusSci)}</strong>（<em>${esc(info.genusSci)}</em>）載有 <strong>${info.genusSpCount}</strong> 種屬級（<code>Genus sp.</code>）香港昆蟲寄主紀錄${info.genusBfCount ? `（含 🦋 ${info.genusBfCount} 種蝴蝶）` : ''}。</span>
        <a href="${taxonUrl('genus', info.genusId)}" class="btn btn-sm btn-soft">查看屬頁昆蟲紀錄 →</a>
      </div>
    `;
  }

  // Case 2: Genus has 0 Genus sp. records, but child species have insect host records
  if (!info.hasDirect && rank === 'genus' && info.childSpCount > 0) {
    return `
      <div class="insects-genus-hint" id="sec-hk-insects" style="margin-bottom:14px;">
        <span>🦋 本屬暫無獨立 <code>Genus sp.</code> 屬級紀錄，但旗下 <strong>${info.childSpCount}</strong> 個物種載有香港昆蟲寄主紀錄${info.childBfSpCount ? `（含 🦋 ${info.childBfSpCount} 種蝴蝶寄主）` : ''}，請點選下方物種查看詳情。</span>
        <a href="#/browse?host=1" class="btn btn-sm btn-soft">🐛 全部寄主植物</a>
      </div>
    `;
  }

  if (!info.hasDirect) return '';

  const cKey = regKey('sec_hkinsects');
  const collapsed = isSectionCollapsed(cKey);
  const title = rank === 'genus'
    ? '🦋 本屬（Genus sp.）香港昆蟲與寄主生態（AFCD 2025）'
    : '🦋 香港昆蟲與寄主生態（AFCD 2025）';

  // Compute order buckets for filter pills
  const orderCounts = new Map();
  let mothCount = 0;
  for (const ins of info.live) {
    if (ins.bf) continue;
    if (ins.ord === 'LEPI') {
      mothCount++;
    } else {
      const k = ins.ord || 'OTHER';
      const prev = orderCounts.get(k) || { code: k, label: ins.ordZh || k, cnt: 0 };
      prev.cnt++;
      orderCounts.set(k, prev);
    }
  }
  const orderBuckets = [...orderCounts.values()].sort((a, b) => b.cnt - a.cnt);

  return `
    <section class="card insects-card collapsible-sec ${collapsed ? 'is-collapsed' : ''}" id="sec-hk-insects" data-sec-key="${cKey}">
      <div class="collapsible-head" data-toggle-sec="${cKey}" role="button" tabindex="0" aria-expanded="${!collapsed}"
        style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:7px; flex-wrap:wrap;">
          <h3 style="margin:0; font-size:1.02rem; color:#B45309;">${title}</h3>
          <span class="badge badge-host">🐛 寄主植物 · 共 ${info.totalDirect} 種昆蟲</span>
          ${info.butterflies.length ? `<span class="badge badge-butterfly">🦋 蝴蝶幼蟲寄主 (${info.butterflies.length})</span>` : ''}
          ${info.stored.length ? `<span class="badge badge-exotic">🌾 儲藏製品 (${info.stored.length})</span>` : ''}
        </div>
        <div class="pill-bar" style="gap:6px; margin-left:auto;">
          <a href="#/browse?host=1" class="btn btn-sm btn-soft" data-no-toggle>🐛 全部寄主植物</a>
          ${renderCollapseChevron(collapsed)}
        </div>
      </div>

      <div class="collapsible-body" style="margin-top:11px;">
        ${info.butterflies.length ? `
          <div class="insects-bf-box">
            <div style="font-size:0.86rem; font-weight:700; color:#9A3412;">
              🦋 蝴蝶幼蟲寄主植物（共 ${info.butterflies.length} 種香港蝴蝶 · 點擊蝴蝶即反查佢嘅所有寄主植物）
            </div>
            <div class="insects-bf-chips">
              ${info.butterflies.map((b) => `
                <a href="#/browse?insect=${b.id}" class="insect-bf-chip" title="點擊查看 ${esc(b.zh || b.sci)} 的所有香港寄主植物">
                  <span>🦋 <strong>${esc(b.zh || b.sci)}</strong></span>
                  ${b.zh ? `<span class="sci-name" style="font-size:0.74rem; color:var(--ink-3);">${esc(b.sci)}</span>` : ''}
                  ${b.famZh ? `<span style="font-size:0.71rem; color:#B45309;">· ${esc(b.famZh)}</span>` : ''}
                </a>
              `).join('')}
            </div>
          </div>
        ` : ''}

        ${info.live.length ? `
          <div class="insects-toolbar" id="hkinsects-toolbar">
            <button type="button" class="pill active" data-ins-ord="ALL">全部活體寄主 (${info.live.length})</button>
            ${info.butterflies.length ? `<button type="button" class="pill" data-ins-ord="BF">🦋 蝴蝶 (${info.butterflies.length})</button>` : ''}
            ${mothCount ? `<button type="button" class="pill" data-ins-ord="MOTH">🌙 蛾類 (${mothCount})</button>` : ''}
            ${orderBuckets.slice(0, 7).map((o) => `
              <button type="button" class="pill" data-ins-ord="${esc(o.code)}">${ORDER_ICON[o.code] || '🐛'} ${esc(o.label)} (${o.cnt})</button>
            `).join('')}
            ${info.live.length > 10 ? `<input type="search" id="hkinsects-search" class="insects-filter-input" placeholder="篩選昆蟲中文名、學名或科名…" />` : ''}
          </div>
          <div id="hkinsects-live-slot"></div>
        ` : ''}

        ${info.stored.length ? `
          <div class="insects-stored-box">
            <div style="font-size:0.86rem; font-weight:700; color:#9A3412; margin-bottom:8px;">
              🌾 儲藏植物製品／乾材／中藥材相關昆蟲（共 ${info.stored.length} 種）
            </div>
            <div class="insects-list">
              ${info.stored.map((s) => renderSingleInsectRowHtml(s, s.part)).join('')}
            </div>
          </div>
        ` : ''}

        ${rank === 'species' && info.genusSpCount > 0 ? `
          <div class="insects-genus-hint">
            <span>💡 <strong>種歸種、屬歸屬</strong>：所屬 <strong>${esc(info.genusZh || info.genusSci)}</strong>（<em>${esc(info.genusSci)}</em>）另有 <strong>${info.genusSpCount}</strong> 種屬級（<code>Genus sp.</code>）寄主昆蟲紀錄。</span>
            <a href="${taxonUrl('genus', info.genusId)}" class="btn btn-sm btn-soft">查看屬頁 →</a>
          </div>
        ` : ''}

        ${rank === 'genus' && info.childSpCount > 0 ? `
          <div class="insects-genus-hint">
            <span>🌿 本屬以上僅列出原書標記為 <code>${esc(detail.sci)} sp.</code> 的屬級紀錄；本屬旗下另有 <strong>${info.childSpCount}</strong> 個物種載有獨立種級寄主紀錄${info.childBfSpCount ? `（含 🦋 ${info.childBfSpCount} 種蝴蝶寄主）` : ''}。</span>
          </div>
        ` : ''}

        <div style="margin-top:9px; font-size:0.75rem; color:var(--ink-3); display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;">
          <span>出處：漁農自然護理署 AFCD《香港昆蟲名錄（第二版，2025）》Part 2（植物寄主 · 儲藏製品 · 天敵名錄）</span>
          <span>💡 點擊「🛡️ 天敵」展開三級營養鏈；點擊「🔍 查其他寄主」反查同種昆蟲所食的其他香港植物</span>
        </div>
      </div>
    </section>
  `;
}

function wireHkInsectsCard(root, info) {
  const sec = root.querySelector('#sec-hk-insects');
  if (!sec) return;
  const liveSlot = sec.querySelector('#hkinsects-live-slot');
  let curOrd = 'ALL';
  let curQ = '';
  let showAll = false;

  const renderLive = () => {
    if (!liveSlot) return;
    const q = curQ.trim().toLowerCase();
    const filtered = info.live.filter((ins) => {
      if (curOrd === 'BF' && !ins.bf) return false;
      if (curOrd === 'MOTH' && (ins.bf || ins.ord !== 'LEPI')) return false;
      if (curOrd !== 'ALL' && curOrd !== 'BF' && curOrd !== 'MOTH' && ins.ord !== curOrd) return false;
      if (q) {
        const hay = `${ins.zh} ${ins.sci} ${ins.en} ${ins.fam} ${ins.famZh} ${ins.ordZh}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    if (!filtered.length) {
      liveSlot.innerHTML = `<div style="font-size:0.82rem; color:var(--ink-3); padding:8px 2px;">沒有符合篩選條件的昆蟲紀錄。</div>`;
      return;
    }
    const LIMIT = 24;
    const shown = showAll ? filtered : filtered.slice(0, LIMIT);
    liveSlot.innerHTML = `
      <div class="insects-list">
        ${shown.map((ins) => renderSingleInsectRowHtml(ins)).join('')}
      </div>
      ${filtered.length > LIMIT ? `
        <div style="margin-top:8px; text-align:center;">
          <button type="button" class="btn btn-sm btn-soft" id="btn-hkinsects-more">
            ${showAll ? `收合至首 ${LIMIT} 種` : `展開全部 ${filtered.length} 種昆蟲（尚餘 ${filtered.length - LIMIT} 種）`}
          </button>
        </div>
      ` : ''}
    `;
    liveSlot.querySelector('#btn-hkinsects-more')?.addEventListener('click', () => {
      showAll = !showAll;
      renderLive();
    });
  };

  renderLive();

  sec.querySelector('#hkinsects-toolbar')?.addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-ins-ord]');
    if (!b) return;
    curOrd = b.dataset.insOrd;
    showAll = false;
    sec.querySelectorAll('#hkinsects-toolbar button[data-ins-ord]').forEach((btn) =>
      btn.classList.toggle('active', btn.dataset.insOrd === curOrd)
    );
    renderLive();
  });

  sec.querySelector('#hkinsects-search')?.addEventListener('input', (ev) => {
    curQ = ev.target.value || '';
    showAll = false;
    renderLive();
  });

  // Event delegation for expanding tri-trophic natural enemy boxes (both live & stored)
  sec.addEventListener('click', (ev) => {
    const btn = ev.target.closest('button[data-toggle-enemies]');
    if (!btn) return;
    const row = btn.closest('.insect-row');
    const box = row?.querySelector(`[data-enemies-box="${btn.dataset.toggleEnemies}"]`);
    if (!box) return;
    box.hidden = !box.hidden;
    btn.classList.toggle('btn-soft', box.hidden);
    btn.classList.toggle('btn-primary', !box.hidden);
  });
}
