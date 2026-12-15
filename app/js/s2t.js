/**
 * Offline Simplified <-> Traditional Chinese Converter & Search Normalizer
 * Powered by build-time generated data/s2t.json (100% offline coverage for FOSZ).
 */
let _phrases = [];
let _s2tChars = Object.create(null);
let _t2sChars = Object.create(null);

export function initS2T(s2tData) {
  _phrases = s2tData?.phrases || [];
  _s2tChars = s2tData?.chars || {};
  _t2sChars = Object.create(null);
  for (const [s, t] of Object.entries(_s2tChars)) {
    if (!_t2sChars[t]) _t2sChars[t] = s;
  }
  // Ensure common HK Traditional -> Simplified search equivalents work both ways
  const extraT2S = {
    '葉': '叶', '莖': '茎', '脈': '脉', '齒': '齿', '圓': '圆', '錐': '锥',
    '總': '总', '傘': '伞', '纖': '纤', '鱗': '鳞', '無': '无', '長': '长',
    '針': '针', '喬': '乔', '樹': '树', '絲': '丝', '鬚': '须', '捲': '卷',
    '複': '复', '單': '单', '雙': '双', '對': '对', '輪': '轮', '兩': '两',
    '狀': '状', '絨': '绒', '綿': '绵', '氈': '毡', '絹': '绢', '鉤': '钩',
    '剛': '刚', '稜': '棱', '溝': '沟', '邊': '边', '緣': '缘', '鈍': '钝',
    '漸': '渐', '狹': '狭', '寬': '宽', '闊': '阔', '質': '质', '澤': '泽',
    '綠': '绿', '紅': '红', '黃': '黄', '藍': '蓝', '淺': '浅', '僅': '仅',
    '條': '条', '個': '个', '種': '种', '屬': '属', '亞': '亚', '變': '变',
    '產': '产', '廣': '广', '東': '东', '門': '门', '灣': '湾', '島': '岛',
    '嶺': '岭', '濕': '湿', '潤': '润', '陰': '阴', '陽': '阳', '藥': '药',
    '觀': '观', '賞': '赏', '園': '园', '蠟': '蜡', '腫': '肿', '傷': '伤',
    '風': '风', '熱': '热', '氣': '气', '頭': '头', '頂': '顶', '側': '侧',
    '內': '内', '間': '间', '連': '连', '離': '离', '開': '开', '閉': '闭',
    '彎': '弯', '皺': '皱', '紋': '纹', '點': '点', '塊': '块', '團': '团',
    '盤': '盘', '鐘': '钟', '壺': '壶', '殼': '壳', '漿': '浆', '莢': '荚',
    '軟': '软', '乾': '干', '幹': '干', '壯': '壮', '細': '细', '極': '极',
    '頗': '颇', '幾': '几', '為': '为', '與': '与', '並': '并', '則': '则',
    '該': '该', '這': '这', '於': '于', '從': '从', '帶': '带', '沒': '没',
    '時': '时', '後': '后', '誌': '志', '錄': '录', '補': '补', '遺': '遗',
    '說': '说', '見': '见', '載': '载', '異': '异', '稱': '称', '習': '习',
    '發': '发', '結': '结', '脫': '脱', '斷': '断', '節': '节', '臍': '脐',
    '網': '网', '軸': '轴', '隱': '隐', '輻': '辐', '雜': '杂', '橢': '椭',
    '腎': '肾', '鋸': '锯', '紙': '纸', '纏': '缠', '繞': '绕', '臥': '卧',
    '傾': '倾', '懸': '悬', '縱': '纵', '橫': '横', '環': '环', '剝': '剥',
    '鐵': '铁', '蓮': '莲', '華': '华', '台灣': '台湾', '臺': '台', '鳳': '凤',
    '龍': '龙', '蘋': '苹', '櫻': '樱', '蘭': '兰', '蕨': '蕨', '蘿': '萝',
  };
  for (const [t, s] of Object.entries(extraT2S)) {
    if (t.length === 1) _t2sChars[t] = s;
  }
}

/** Convert Simplified Chinese to Hong Kong Traditional Chinese. */
export function toTraditional(text) {
  if (!text) return '';
  let out = String(text);
  for (let i = 0; i < _phrases.length; i++) {
    const [k, v] = _phrases[i];
    if (out.includes(k)) out = out.split(k).join(v);
  }
  let res = '';
  for (let i = 0; i < out.length; i++) {
    const ch = out[i];
    res += _s2tChars[ch] || ch;
  }
  return res;
}

/** Normalize text (lowercase + Traditional->Simplified) so 繁簡通搜 always matches. */
export function normalizeSearch(text) {
  if (!text) return '';
  const lower = String(text).toLowerCase().trim();
  let res = '';
  for (let i = 0; i < lower.length; i++) {
    const ch = lower[i];
    res += _t2sChars[ch] || ch;
  }
  return res;
}
