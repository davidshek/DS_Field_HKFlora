/**
 * Zero-Dependency XSS-Safe Offline Markdown Renderer for Field Identification Notes (v3.1.0)
 * Supports:
 *  - Headings (#, ##, ###)
 *  - Bold (**text**), Italic (*text*), Inline code (`code`)
 *  - Bullet lists (- / *), Numbered lists (1. ), Checklists (- [ ] / - [x])
 *  - Blockquotes (> ), Horizontal rules (---)
 *  - Safe internal app links [Label](#/taxon/...) & https:// external links
 *  - Clickable #TagName pills linking directly to #/browse?tag=<TagName>
 */
import { esc } from './store.js';

function renderInline(raw) {
  let s = esc(raw);

  // 1. Safe Markdown links [label](url) — allow only #/... or https?://...
  s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
    const cleanUrl = url.replace(/&amp;/g, '&');
    if (cleanUrl.startsWith('#/')) {
      return `<a href="${cleanUrl}" class="md-int-link">${label}</a>`;
    }
    if (/^https?:\/\//i.test(cleanUrl)) {
      return `<a href="${cleanUrl}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`;
    }
    return label;
  });

  // 2. Inline code `code`
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>');

  // 3. Bold **text** and Italic *text*
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1<em>$2</em>');

  // 4. Clickable #Tag chips (avoid matching inside href="#/..." by requiring start/space before #)
  s = s.replace(/(^|[\s（(，,、])#([\u4e00-\u9fffA-Za-z0-9_\-]{1,24})/g, (m, pre, tag) => {
    return `${pre}<a href="#/browse?tag=${encodeURIComponent(tag)}" class="user-tag-chip md-tag-link">#${tag}</a>`;
  });

  return s;
}

export function renderMarkdown(mdText) {
  if (!mdText || !mdText.trim()) return '';
  const lines = String(mdText).replace(/\r\n?/g, '\n').split('\n');
  const out = [];
  let inUl = false;
  let inOl = false;
  let inQuote = false;

  const closeLists = () => {
    if (inUl) { out.push('</ul>'); inUl = false; }
    if (inOl) { out.push('</ol>'); inOl = false; }
  };
  const closeQuote = () => {
    if (inQuote) { out.push('</blockquote>'); inQuote = false; }
  };

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();

    if (!trimmed) {
      closeLists();
      closeQuote();
      continue;
    }

    // Horizontal rule
    if (/^[-*_]{3,}$/.test(trimmed)) {
      closeLists();
      closeQuote();
      out.push('<hr/>');
      continue;
    }

    // Headings
    const hMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (hMatch) {
      closeLists();
      closeQuote();
      const lvl = Math.min(4, hMatch[1].length + 1); // # -> h2, ## -> h3, ### -> h4 inside card
      out.push(`<h${lvl}>${renderInline(hMatch[2])}</h${lvl}>`);
      continue;
    }

    // Blockquote
    if (trimmed.startsWith('>')) {
      closeLists();
      if (!inQuote) {
        out.push('<blockquote>');
        inQuote = true;
      }
      out.push(`<p>${renderInline(trimmed.replace(/^>\s?/, ''))}</p>`);
      continue;
    } else {
      closeQuote();
    }

    // Checklist items: - [ ] or - [x]
    const chkMatch = trimmed.match(/^[-*]\s+\[([ xX])\]\s+(.+)$/);
    if (chkMatch) {
      if (inOl) { out.push('</ol>'); inOl = false; }
      if (!inUl) { out.push('<ul class="md-checklist">'); inUl = true; }
      const checked = chkMatch[1].toLowerCase() === 'x';
      out.push(`<li class="md-chk ${checked ? 'done' : ''}"><span>${checked ? '☑️' : '⬜'}</span> <span>${renderInline(chkMatch[2])}</span></li>`);
      continue;
    }

    // Bullet list
    const ulMatch = trimmed.match(/^[-*•]\s+(.+)$/);
    if (ulMatch) {
      if (inOl) { out.push('</ol>'); inOl = false; }
      if (!inUl) { out.push('<ul>'); inUl = true; }
      out.push(`<li>${renderInline(ulMatch[1])}</li>`);
      continue;
    }

    // Ordered list
    const olMatch = trimmed.match(/^\d+[.)]\s+(.+)$/);
    if (olMatch) {
      if (inUl) { out.push('</ul>'); inUl = false; }
      if (!inOl) { out.push('<ol>'); inOl = true; }
      out.push(`<li>${renderInline(olMatch[1])}</li>`);
      continue;
    }

    // Regular paragraph
    closeLists();
    out.push(`<p>${renderInline(trimmed)}</p>`);
  }

  closeLists();
  closeQuote();
  return `<div class="md-body">${out.join('')}</div>`;
}
