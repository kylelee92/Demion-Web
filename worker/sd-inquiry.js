// sd.demion.co · sd1.demion.co — 스타일대디 시안의 문의 접수
// 정적 파일은 Cloudflare가 먼저 내보내고, 파일이 없는 경로만 여기로 온다.
// POST /api/inquiry (multipart/form-data) → Email Routing(send_email)으로 INQUIRY_TO에 메일을 보낸다.
// 받는 주소(contact@style-daddy.com)는 Cloudflare Email Routing에서 '인증된 받는 주소'여야 보내진다.
// 브랜드 문의는 소개서 파일 1개를 첨부로 붙인다 (최대 10MB).
import { EmailMessage } from 'cloudflare:email';

const MAX_FILE = 10 * 1024 * 1024;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const ALLOWED_EXT = /\.(pdf|pptx?|key|docx?|hwp|jpe?g|png|zip)$/i;

// 폼 종류별 항목: [이름, 라벨, 필수 여부, 최대 길이]
const FORMS = {
  brand: {
    title: '브랜드 입점 문의',
    fields: [
      ['company', '회사·브랜드명', true, 100],
      ['name', '담당자 이름', true, 60],
      ['phone', '연락처', true, 40],
      ['email', '이메일', true, 200],
      ['category', '상품 카테고리', true, 40],
      ['site', '브랜드 홈페이지·인스타그램', false, 300],
      ['ways', '희망 진행 방식', false, 300],
      ['plan', '예상 일정·예산', false, 300],
      ['message', '문의 내용', true, 5000],
    ],
    who: f => f.company,
  },
  creator: {
    title: '인플루언서 협업 문의',
    fields: [
      ['handle', '활동명', true, 60],
      ['name', '이름', true, 60],
      ['phone', '연락처', true, 40],
      ['channel', '대표 채널 주소', true, 500],
      ['followers', '팔로워 수', false, 60],
      ['fields', '주요 분야', false, 200],
      ['interests', '관심 있는 협업', false, 300],
      ['message', '하고 싶은 말', true, 5000],
    ],
    who: f => f.handle,
  },
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== '/api/inquiry') return new Response('Not found', { status: 404 });
    if (request.method !== 'POST') return json({ error: 'method' }, 405);

    // 다른 사이트에서 이 주소로 폼을 쏘지 못하게
    const origin = request.headers.get('Origin');
    if (origin && new URL(origin).host !== url.host) return json({ error: 'origin' }, 403);

    let d;
    try { d = await request.formData(); } catch { return json({ error: 'bad_form' }, 400); }

    // 사람에게는 보이지 않는 칸. 채워져 있으면 봇으로 보고 조용히 버린다
    if (d.get('website')) return json({ ok: true });

    const form = FORMS[d.get('type')];
    if (!form) return json({ error: 'type' }, 400);
    if (d.get('agree') !== 'yes') return json({ error: 'no_consent' }, 400);

    const f = {};
    for (const [k, , req, max] of form.fields) {
      f[k] = d.getAll(k).map(v => String(v).trim()).filter(Boolean).join(', ').slice(0, max);
      if (req && !f[k]) return json({ error: 'invalid', field: k }, 400);
    }
    if (f.email && !EMAIL.test(f.email)) return json({ error: 'invalid', field: 'email' }, 400);

    let file = d.get('file');
    if (!(file && typeof file === 'object' && file.size)) file = null;
    if (file && file.size > MAX_FILE) return json({ error: 'file_size' }, 413);
    if (file && !ALLOWED_EXT.test(file.name || '')) return json({ error: 'file_type' }, 415);

    if (!env.INQUIRY_MAIL || !env.INQUIRY_TO) return json({ error: 'not_configured' }, 503);

    const site = url.host;
    // 영어·일본어·중국어 페이지에서 온 문의는 제목과 본문에 언어를 붙인다 (선택지 값도 그 언어로 온다)
    const LANG = { en: 'English', ja: '日本語', zh: '中文' }[d.get('lang')] || '';
    const tag = LANG ? ` · ${LANG}` : '';
    const from = env.INQUIRY_FROM || 'inquiry@demion.co';
    const line = s => s.replace(/[\r\n]+/g, ' ');
    const body = [
      `[${form.title}] ${site}${tag}`,
      '',
      ...form.fields.map(([k, label]) => k === 'message' ? '' : `${label}: ${f[k] || '-'}`).filter(Boolean),
      '',
      form.fields.find(x => x[0] === 'message')[1],
      '--------',
      f.message,
      '',
      file ? `첨부: ${file.name} (${Math.round(file.size / 1024)}KB)` : '첨부: 없음',
      '개인정보 수집·이용 동의: 동의함',
      `— ${site} 문의 폼, ${new Date().toISOString()}`,
    ].join('\n');

    const boundary = 'sd-' + crypto.randomUUID();
    const head = [
      `From: ${word('스타일대디 홈페이지 문의')} <${from}>`,
      `To: <${env.INQUIRY_TO}>`,
      ...(f.email ? [`Reply-To: ${word(line(f.name))} <${f.email}>`] : []),
      `Subject: ${word(`[${form.title}${tag}] ${line(form.who(f))} · ${line(f.name)}`)}`,
      `Message-ID: <${crypto.randomUUID()}@demion.co>`,
      `Date: ${new Date().toUTCString()}`,
      'MIME-Version: 1.0',
    ];
    const text = ['Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: base64', '', wrap(b64(new TextEncoder().encode(body)))];
    let raw;
    if (file) {
      const bytes = new Uint8Array(await file.arrayBuffer());
      const name = file.name || 'attachment';
      raw = [
        ...head,
        `Content-Type: multipart/mixed; boundary="${boundary}"`,
        '',
        `--${boundary}`,
        ...text,
        `--${boundary}`,
        `Content-Type: ${file.type || 'application/octet-stream'}; name="${word(name)}"`,
        'Content-Transfer-Encoding: base64',
        `Content-Disposition: attachment; filename="${word(name)}"`,
        '',
        wrap(b64(bytes)),
        `--${boundary}--`,
        '',
      ].join('\r\n');
    } else {
      raw = [...head, ...text].join('\r\n');
    }

    try {
      await env.INQUIRY_MAIL.send(new EmailMessage(from, env.INQUIRY_TO, raw));
    } catch (e) {
      console.error('send_email failed', e);
      return json({ error: 'send_failed' }, 502);
    }
    return json({ ok: true });
  },
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
}

function b64(bytes) {
  let bin = '';
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
const wrap = s => s.replace(/.{76}/g, '$&\r\n');
const word = s => `=?UTF-8?B?${b64(new TextEncoder().encode(s))}?=`;
