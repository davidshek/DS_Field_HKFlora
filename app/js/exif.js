/**
 * Pure JavaScript Zero-Dependency JPEG EXIF Parser
 * Extracts GPS Latitude, Longitude (decimal degrees), and DateTimeOriginal
 * from user-uploaded hiking plant photos, plus client-side image compression.
 */

export async function extractPhotoExif(file) {
  try {
    const buf = await file.slice(0, 262144).arrayBuffer(); // EXIF lives in first 256KB
    const view = new DataView(buf);
    if (view.byteLength < 12 || view.getUint16(0, false) !== 0xFFD8) {
      return { lat: null, lng: null, date: null };
    }

    let offset = 2;
    while (offset + 4 < view.byteLength) {
      const marker = view.getUint16(offset, false);
      offset += 2;
      if (marker === 0xFFE1) {
        // APP1 segment — check "Exif\0\0"
        if (offset + 8 > view.byteLength) break;
        if (view.getUint32(offset + 2, false) === 0x45786966) {
          return parseTiffExif(view, offset + 8);
        }
        break;
      } else if ((marker & 0xFF00) !== 0xFF00) {
        break;
      } else {
        const segLen = view.getUint16(offset, false);
        if (segLen < 2) break;
        offset += segLen;
      }
    }
  } catch (_) {
    // Non-JPEG or stripped EXIF
  }
  return { lat: null, lng: null, date: null };
}

function parseTiffExif(view, tiffStart) {
  const le = view.getUint16(tiffStart, false) === 0x4949;
  const firstIfdOff = view.getUint32(tiffStart + 4, le);
  const ifd0 = readIfd(view, tiffStart, tiffStart + firstIfdOff, le);

  let dateStr = null;
  if (ifd0[0x8769]) {
    const exifIfd = readIfd(view, tiffStart, tiffStart + ifd0[0x8769], le);
    dateStr = exifIfd[0x9003] || exifIfd[0x9004] || null;
  }
  if (!dateStr && ifd0[0x0132]) dateStr = ifd0[0x0132];
  let isoDate = null;
  if (typeof dateStr === 'string') {
    const m = dateStr.match(/(\d{4}):(\d{2}):(\d{2})/);
    if (m) isoDate = `${m[1]}-${m[2]}-${m[3]}`;
  }

  let lat = null;
  let lng = null;
  if (ifd0[0x8825]) {
    const gpsIfd = readIfd(view, tiffStart, tiffStart + ifd0[0x8825], le);
    if (Array.isArray(gpsIfd[0x0002]) && gpsIfd[0x0002].length === 3) {
      lat = dmsToDec(gpsIfd[0x0002], gpsIfd[0x0001] || 'N');
    }
    if (Array.isArray(gpsIfd[0x0004]) && gpsIfd[0x0004].length === 3) {
      lng = dmsToDec(gpsIfd[0x0004], gpsIfd[0x0003] || 'E');
    }
    if (lat !== null && (lat < -90 || lat > 90 || Number.isNaN(lat))) lat = null;
    if (lng !== null && (lng < -180 || lng > 180 || Number.isNaN(lng))) lng = null;
  }
  return {
    lat: lat !== null ? Number(lat.toFixed(6)) : null,
    lng: lng !== null ? Number(lng.toFixed(6)) : null,
    date: isoDate,
  };
}

function dmsToDec([d, m, s], ref) {
  let val = d + m / 60 + s / 3600;
  if (ref === 'S' || ref === 'W') val = -val;
  return val;
}

function readIfd(view, tiffStart, dirStart, le) {
  const tags = {};
  if (dirStart + 2 > view.byteLength) return tags;
  const count = view.getUint16(dirStart, le);
  for (let i = 0; i < count; i++) {
    const ent = dirStart + 2 + i * 12;
    if (ent + 12 > view.byteLength) break;
    const tag = view.getUint16(ent, le);
    const type = view.getUint16(ent + 2, le);
    const num = view.getUint32(ent + 4, le);
    const valOff = ent + 8;

    if (type === 2) {
      // ASCII
      const off = num > 4 ? tiffStart + view.getUint32(valOff, le) : valOff;
      if (off + num <= view.byteLength) {
        let s = '';
        for (let j = 0; j < num - 1; j++) {
          const c = view.getUint8(off + j);
          if (c === 0) break;
          s += String.fromCharCode(c);
        }
        tags[tag] = s.trim();
      }
    } else if (type === 3 && num === 1) {
      tags[tag] = view.getUint16(valOff, le);
    } else if (type === 4 && num === 1) {
      tags[tag] = view.getUint32(valOff, le);
    } else if (type === 5) {
      // RATIONAL (pairs of uint32)
      const off = tiffStart + view.getUint32(valOff, le);
      if (off + num * 8 <= view.byteLength) {
        const arr = [];
        for (let j = 0; j < num; j++) {
          const n = view.getUint32(off + j * 8, le);
          const d = view.getUint32(off + j * 8 + 4, le);
          arr.push(d ? n / d : 0);
        }
        tags[tag] = num === 1 ? arr[0] : arr;
      }
    }
  }
  return tags;
}

/** Compress uploaded photo to crisp mobile-friendly JPEG DataURL for IndexedDB storage. */
export function compressImageFile(file, maxDim = 1280, quality = 0.82) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('讀取圖片失敗'));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error('圖片格式不支援'));
      img.onload = () => {
        let { width, height } = img;
        if (width > maxDim || height > maxDim) {
          const scale = maxDim / Math.max(width, height);
          width = Math.round(width * scale);
          height = Math.round(height * scale);
        }
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, width, height);
        resolve(canvas.toDataURL('image/jpeg', quality));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}
