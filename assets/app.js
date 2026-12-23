/* 알바보험돋보기 ALBA INSURANCE — 2026 vs 2027 고용보험 가입 판정기
   기준: 고용보험법 제10조(법률 제21473호, 제10조 2027-01-01 시행) · 고용보험법 시행령 제3조 현행(대통령령 제36588호)
        · 고용보험법 시행령 일부개정령안 입법예고(고용노동부 공고 제2026-357호, 월 보수 80만원 — 시행령 공포 전)
        · 2027 최저임금 고시(고용노동부 고시 제2026-60호, 10,700원) · 고용산재보험료징수법 시행령 제12조(실업급여 1.8%)
   서버 전송 0 · 로그인 0 · 외부 요청은 웹폰트뿐. 체크리스트만 이 브라우저(localStorage)에 저장. */
(function () {
  'use strict';

  /* ── 규정 수치 (2026-12-23 재확인) ───────────────────────────── */
  var D = {
    CHECK_DATE: '2026-12-23',
    W: 365 / 7 / 12,            /* 월 평균 주 수 4.345238 */
    MIN_WAGE_2027: 10700,       /* 고용노동부 고시 제2026-60호 (2026-08-05) */
    MIN_WAGE_2026: 10320,
    LIMIT_2027: 800000,         /* 시행령 개정 예고안 — 1개월 보수 80만원 */
    WEEK_HOURS_2026: 15,        /* 현행 시행령 제3조① */
    MONTH_HOURS_2026: 60,
    PREM_EE: 0.009,             /* 실업급여 근로자 0.9% */
    PREM_ER: 0.009,             /* 실업급여 사업주 0.9% */
    STAB_PUB: 0.0025,           /* 고용안정·직업능력개발 150인 미만 0.25% */
    PREM_EE_AN: 0.010,          /* 인상안(공고 2026-450호, 공포 전) */
    PREM_ER_AN: 0.010,
    BEN_LOW_2027: 68480,        /* 10,700 × 8 × 80% */
    BEN_HIGH_2027: 68100,       /* 기초일액 113,500 × 60% (현행 시행령 제68조) */
    BEN_LOW_2026: 66048,
    BEN_HIGH_AN: 70568          /* 446호 개정안 계산값, 공포 전 */
  };

  var DEFAULT = {
    wage: 15500, hours: 12, jobs: '1', wage2: 12000, hours2: 8,
    holiday: 'auto', longTerm: 'no', daily: 'no', senior: 'no', prior: 'no',
    combineMonth: '2027-01'
  };
  var state = clone(DEFAULT);
  var CHECK_KEY = 'alba.checks.v1';
  var CHECK_TOTAL = 8;

  function $(id) { return document.getElementById(id); }
  function qsa(sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function round1(n) { return Math.round(n * 10) / 10; }
  function round2(n) { return Math.round(n * 100) / 100; }
  function num(n) { return Math.round(n).toLocaleString('ko-KR'); }
  function numOr(v, dflt) {
    var n = Number(String(v === undefined || v === null ? '' : v).replace(/[^0-9.\-]/g, ''));
    if (!isFinite(n)) return dflt;
    return n;
  }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function won(w) { return num(w) + '원'; }
  function fmt1(n) { var r = round1(n); return (Math.abs(r - Math.round(r)) < 0.0001 ? num(r) : r.toFixed(1)); }

  /* ── 계산 엔진 ───────────────────────────────────────────────── */
  function jobCalc(wage, hours, holidayMode) {
    var w = Math.max(0, numOr(wage, 0));
    var h = Math.max(0, numOr(hours, 0));
    var mh = h * D.W;                                       /* 월 소정근로시간 */
    var base = w * h * D.W;                                 /* 기본급 상당 */
    var holHours = (h >= 15) ? Math.min(h, 40) / 40 * 8 : 0; /* 주휴시간(주 15시간 이상, 주 40시간 상한) */
    var holidayOn = (h >= 15) && holidayMode !== 'no';
    var holPay = holidayOn ? w * holHours * D.W : 0;
    var pay = Math.round(base + holPay);
    return {
      wage: w, hours: h, monthlyHours: mh, weeklyPay: Math.round(w * h),
      base: Math.round(base), holidayHours: holHours, holidayOn: holidayOn,
      holidayPay: Math.round(holPay), pay: pay
    };
  }

  function addMonths(y, mo, d) {
    var idx = y * 12 + (mo - 1) + d;
    return { y: Math.floor(idx / 12), m: idx % 12 + 1 };
  }
  function deadlineOf(ym) {
    var m = /^(\d{4})-(\d{2})$/.exec(String(ym || ''));
    var y = m ? Number(m[1]) : 2027, mo = m ? Number(m[2]) : 1;
    if (!m || mo < 1 || mo > 12) { y = 2027; mo = 1; }
    var s = addMonths(y, mo, 1), e = addMonths(y, mo, 3);
    var last = new Date(e.y, e.m, 0).getDate();
    return {
      target: y + '-' + pad2(mo),
      start: s.y + '-' + pad2(s.m) + '-01',
      end: e.y + '-' + pad2(e.m) + '-' + pad2(last),
      targetLabel: y + '년 ' + mo + '월',
      startLabel: s.y + '년 ' + s.m + '월 1일',
      endLabel: e.y + '년 ' + e.m + '월 ' + last + '일'
    };
  }

  function judge(input) {
    var st = clone(DEFAULT);
    if (input) for (var k in input) if (Object.prototype.hasOwnProperty.call(input, k)) st[k] = input[k];
    var two = st.jobs === '2';
    var j1 = jobCalc(st.wage, st.hours, st.holiday);
    var j2 = two ? jobCalc(st.wage2, st.hours2, st.holiday) : null;
    var pay = j1.pay + (j2 ? j2.pay : 0);
    var senior = st.senior === 'yes';
    var daily = st.daily === 'yes';
    var longTerm = st.longTerm === 'yes';
    var prior = st.prior === 'yes';

    /* 2026 (현행): 주 15시간 미만 또는 월 60시간 미만 → 제외. 일용·3개월 이상은 예외 */
    var ok26_1 = j1.hours >= 15 && j1.monthlyHours >= 60 - 1e-9;
    var ok26_2 = j2 ? (j2.hours >= 15 && j2.monthlyHours >= 60 - 1e-9) : false;
    var st26;
    if (senior) st26 = 'senior';
    else if (daily || longTerm) st26 = 'applied';
    else if (prior) st26 = 'applied';
    else st26 = (ok26_1 || ok26_2) ? 'applied' : 'excluded';

    /* 2027 (개정): 월 보수 80만원 미만 → 제외(예고안). 일용·3개월·합산신청·경과조치 예외 */
    var m1 = j1.pay >= D.LIMIT_2027;
    var m2 = j2 ? j2.pay >= D.LIMIT_2027 : false;
    var st27;
    if (senior) st27 = 'senior';
    else if (daily) st27 = 'applied';
    else if (longTerm) st27 = 'applied';
    else if (m1 || m2) st27 = 'applied';
    else if (prior) st27 = 'maintained';
    else if (j2 && pay >= D.LIMIT_2027) st27 = 'combine';
    else st27 = 'excluded';

    var why26 = 'none';
    if (st26 === 'excluded') {
      var w1 = j1.hours < D.WEEK_HOURS_2026, mo1 = j1.monthlyHours < D.MONTH_HOURS_2026 - 1e-9;
      if (j2) {
        var w2 = j2.hours < D.WEEK_HOURS_2026, mo2 = j2.monthlyHours < D.MONTH_HOURS_2026 - 1e-9;
        why26 = (w1 || mo1) && (w2 || mo2) ? 'both_jobs' : 'hours';
      } else why26 = w1 ? 'weekly' : (mo1 ? 'monthly' : 'hours');
    }

    var ee = Math.round(pay * D.PREM_EE);
    var erU = Math.round(pay * D.PREM_ER);
    var erS = Math.round(pay * D.STAB_PUB);
    var er = erU + erS;
    var eeAn = Math.round(pay * D.PREM_EE_AN);
    var erAn = Math.round(pay * (D.PREM_ER_AN + D.STAB_PUB));

    return {
      j1: j1, j2: j2, pay: pay, sum: pay, gap: D.LIMIT_2027 - pay,
      ok26_1: ok26_1, ok26_2: ok26_2, st26: st26, st27: st27, why26: why26,
      meets27: m1 || m2, senior: senior, daily: daily, longTerm: longTerm, prior: prior, two: two,
      ee: ee, er: er, erU: erU, erS: erS, total: ee + er, eeAn: eeAn, erAn: erAn,
      deadline: deadlineOf(st.combineMonth)
    };
  }

  /* ── 문구 ─────────────────────────────────────────────────────── */
  function jobLine(j) {
    return '주 ' + fmt1(j.hours) + '시간 × 시급 ' + num(j.wage) + '원';
  }
  function payLine(r) {
    if (r.two) return '두 곳 월 보수 합계 ';
    return '';
  }

  function describe(r) {
    var tone = 'slate', main = '', sub = '', chips = [];
    var over = r.pay - D.LIMIT_2027;
    var short_ = D.LIMIT_2027 - r.pay;
    var j1 = r.j1, j2 = r.j2;
    var mLab = '주 ' + fmt1(j1.hours) + '시간(월 ' + fmt1(j1.monthlyHours) + '시간)';

    if (r.st27 === 'senior') {
      tone = 'coral';
      main = '65세 이후 새로 취업 → <em>제외</em>';
      sub = '65세 이후에 새로 고용되거나 자영업을 시작한 사람은 고용보험(고용안정·직업능력개발사업, 실업급여)이 적용되지 않아요(고용보험법 제10조③). 65세 전부터 피보험자격을 유지하던 사람이 계속 일하는 경우는 예외예요.';
      chips = ['65세 이후 신규 고용', '고용보험 미적용'];
      return { tone: tone, main: main, sub: sub, chips: chips };
    }

    if (r.st26 === 'excluded' && r.st27 === 'applied') {
      tone = 'emerald';
      main = '2026 제외 → 2027 <em>가입</em>';
      sub = jobLine(j1) + ' = 월 보수 <b>' + won(r.pay) + (r.two ? ' (두 곳 합계)' : '') + '</b>. 2026년에는 ' +
        mLab + '이라 주 15시간 미만으로 제외지만, 2027년 1월 1일부터는 월 80만원 기준을 <b>' + won(over) +
        ' 넘어</b> 새로 가입돼요.';
      chips = ['2026: 제외', '2027: 가입', '월 보수 ' + won(r.pay), '80만원 +' + won(over)];
    } else if (r.st26 === 'applied' && r.st27 === 'applied') {
      tone = 'emerald';
      main = '2026 가입 → 2027 <em>가입</em>';
      if (r.longTerm || r.daily) {
        sub = (r.daily ? '일용근로자' : '같은 사업장에서 3개월 이상 계속 근무') + '라서 2026·2027 모두 보수·시간과 상관없이 고용보험이 적용돼요. 월 보수는 <b>' + won(r.pay) + '</b>이에요.';
      } else if (r.prior && !r.meets27) {
        sub = '2027년 1월 1일 전 가입자(경과조치)라 2026·2027 모두 자격이 유지돼요. 월 보수 <b>' + won(r.pay) + '</b>은 80만원에 ' + won(short_) + ' 못 미치지만, <b>최초 이직 전까지</b> 종전 규정으로 자격이 유지돼요.';
      } else {
        sub = jobLine(j1) + ' = 월 보수 <b>' + won(r.pay) + (r.two ? ' (두 곳 합계)' : '') + '</b>. 2026 기준(주 15시간·월 60시간)과 2027 기준(월 보수 80만원)을 모두 넘어서 <b>계속 가입</b>돼요. 80만원 기준을 ' + won(over) + ' 넘었어요.';
      }
      chips = ['2026: 가입', '2027: 가입', '월 보수 ' + won(r.pay), '80만원 +' + won(over)];
      if (r.longTerm) chips.push('3개월 이상 계속 근로');
      if (r.daily) chips.push('일용근로자');
      if (r.prior && !r.meets27) chips.push('경과조치');
    } else if (r.st26 === 'applied' && r.st27 === 'excluded') {
      tone = 'coral';
      main = '2026 가입 → 2027 <em>제외</em>';
      sub = mLab + '이라 2026년에는 가입되지만, 월 보수 <b>' + won(r.pay) + '</b>이 80만원에 <b>' + won(short_) +
        ' 못 미쳐</b> 2027년에는 제외돼요. <b>3개월 이상 계속 근무</b>하면 보수와 상관없이 가입되고, 2027년 1월 1일 전부터 가입 중이었다면 경과조치로 유지돼요.';
      chips = ['2026: 가입', '2027: 제외', '월 보수 ' + won(r.pay), '80만원 −' + won(short_)];
    } else if (r.st27 === 'maintained') {
      tone = 'emerald';
      main = '경과조치로 2027년도 <em>유지</em>';
      sub = '2027년 1월 1일 전에 고용보험 피보험자격을 취득했고 아직 이직하지 않았어요. 월 보수 <b>' + won(r.pay) + '</b>이 80만원에 ' + won(short_) +
        ' 못 미치더라도 <b>최초 이직 전까지 종전 기준으로 자격이 유지</b>돼요(고용보험법 부칙 제2조).';
      chips = ['2026: 가입', '2027: 경과조치 유지', '월 보수 ' + won(r.pay)];
    } else if (r.st27 === 'combine') {
      tone = 'amber';
      main = '두 곳 합계 <em>합산 신청</em>이면 가입';
      sub = '두 일자리 월 보수 합계는 <b>' + won(r.pay) + '</b>이에요(각각 80만원 미만). 합계가 80만원 이상이면 <b>본인 신청</b>으로 고용보험에 가입할 수 있어요. ' +
        r.deadline.targetLabel + ' 대상이면 신청 기간은 <b>' + r.deadline.startLabel + ' ~ ' + r.deadline.endLabel + '</b>이에요.';
      chips = ['2026: 제외', '2027: 합산 신청 시 가입', '합계 ' + won(r.pay), '신청 ' + r.deadline.start + ' ~ ' + r.deadline.end];
    } else {
      tone = 'slate';
      main = '2026 제외 → 2027 <em>제외</em>';
      sub = '주 ' + fmt1(r.two ? j1.hours + j2.hours : j1.hours) + '시간(월 ' + fmt1(r.two ? j1.monthlyHours + j2.monthlyHours : j1.monthlyHours) + '시간)이라 2026년 제외. 2027년에는 월 보수 <b>' + won(r.pay) + '</b>이 80만원에 <b>' + won(short_) +
        ' 못 미쳐</b> 제외돼요. <b>3개월 이상 계속 근무</b>하거나 두 곳 합산(합계 80만원 이상·본인 신청)이면 가입될 수 있어요.';
      chips = ['2026: 제외', '2027: 제외', '월 보수 ' + won(r.pay), '80만원 −' + won(short_)];
    }

    if (r.st26 !== 'senior' && r.st27 !== 'senior') {
      if (r.daily && r.st27 === 'applied' && r.st26 === 'excluded') chips.push('일용근로자');
      if (r.longTerm && r.st27 === 'applied' && r.st26 === 'excluded') chips.push('3개월 이상 계속 근로');
      if (j1.holidayOn) chips.push('주휴 포함');
      if (r.two) chips.push('일자리 2곳');
    }
    return { tone: tone, main: main, sub: sub, chips: chips };
  }

  /* ── 렌더 ────────────────────────────────────────────────────── */
  function gateRow(kind, title, detail, value) {
    var ic = kind === 'ok' ? '✓' : (kind === 'no' ? '✕' : (kind === 'warn' ? '!' : '–'));
    return '<li class="gate-row ' + (kind || '') + '"><span class="gate-ic" aria-hidden="true">' + ic + '</span>' +
      '<span class="gate-t">' + title + (detail ? '<i>' + detail + '</i>' : '') + '</span>' +
      '<span class="gate-v">' + value + '</span></li>';
  }

  function render() {
    var r = judge(state);
    var j1 = r.j1, j2 = r.j2;
    var d = describe(r);

    /* 결과 카드 */
    $('verdict').setAttribute('data-tone', d.tone);
    $('v-main').innerHTML = d.main;
    $('v-sub').innerHTML = d.sub;
    $('v-chips').innerHTML = d.chips.map(function (c, i) {
      return '<span class="vchip' + (i === 1 && d.tone === 'emerald' ? ' lime' : (i === 1 && d.tone === 'coral' ? ' warn' : '')) + '">' + c + '</span>';
    }).join('');

    /* KPI */
    $('k-pay').textContent = won(r.pay);
    $('k-pay-s').textContent = (r.two ? '두 곳 합계 · ' : '') + '주 ' + fmt1(j1.hours) + 'h × ' + num(j1.wage) + '원' + (j1.holidayOn ? ' · 주휴 포함' : ' · 주휴 없음');
    var gapBox = $('k-gap-box');
    if (r.pay >= D.LIMIT_2027) {
      $('k-gap').textContent = won(r.pay - D.LIMIT_2027) + ' 초과';
      $('k-gap-s').textContent = '2027 기준 800,000원 넘음';
      gapBox.className = 'kpi hi';
    } else {
      $('k-gap').textContent = won(D.LIMIT_2027 - r.pay) + ' 부족';
      $('k-gap-s').textContent = '2027 기준 800,000원까지';
      gapBox.className = 'kpi warn';
    }
    $('k-ee').textContent = won(r.ee);
    $('k-ee-s').textContent = '실업급여 0.9% · 가입 시';
    $('k-er').textContent = won(r.er);
    $('k-er-s').textContent = '실업급여 0.9% + 고용안정 0.25%';

    /* 2026 카드 */
    var c26 = $('door-2026');
    var s26 = $('d26-status'), rows26 = $('d26-rows');
    if (r.st26 === 'applied') {
      c26.className = 'door is-ok';
      s26.innerHTML = '가입 <small>' + (r.daily ? '일용근로자 적용' : (r.longTerm ? '3개월 이상 계속 근로' : (r.prior ? '이미 가입 중(경과조치)' : '주 15시간·월 60시간 이상'))) + '</small>';
    } else if (r.st26 === 'senior') {
      c26.className = 'door is-no';
      s26.innerHTML = '제외 <small>65세 이후 신규 고용</small>';
    } else {
      c26.className = 'door is-no';
      s26.innerHTML = '제외 <small>' + (r.why26 === 'weekly' ? '주 15시간 미만' : (r.why26 === 'monthly' ? '월 60시간 미만' : '주 15시간·월 60시간 미만')) + '</small>';
    }
    var h26 = r.two ? '' : '';
    var rows26h = '';
    rows26h += gateRow(j1.hours >= 15 ? 'ok' : 'no', '주 소정근로시간', fmt1(j1.hours) + '시간/주',
      j1.hours >= 15 ? '15시간 이상' : '15시간 미만');
    rows26h += gateRow(j1.monthlyHours >= 60 - 1e-9 ? 'ok' : 'no', '월 소정근로시간', fmt1(j1.monthlyHours) + '시간/월 (주 × 4.345)',
      j1.monthlyHours >= 60 - 1e-9 ? '60시간 이상' : '60시간 미만');
    if (r.two) {
      rows26h += gateRow(j2.hours >= 15 ? 'ok' : 'no', '다른 일자리', fmt1(j2.hours) + '시간/주 · ' + won(j2.pay),
        j2.hours >= 15 ? '15시간 이상' : '15시간 미만');
    }
    rows26h += gateRow('neutral', '월 보수', won(r.pay) + ' · 2026년에는 보지 않아요', '기준 없음');
    if (r.longTerm) rows26h += gateRow('ok', '예외: 3개월 이상 계속 근로', '기간 조건 충족', '적용');
    if (r.daily) rows26h += gateRow('ok', '예외: 일용근로자', '1개월 미만 고용', '적용');
    if (r.prior) rows26h += gateRow('ok', '이미 가입 중', '2027-01-01 전 피보험자격 취득', '적용');
    rows26.innerHTML = rows26h;

    /* 2027 카드 */
    var c27 = $('door-2027');
    var s27 = $('d27-status'), rows27 = $('d27-rows');
    if (r.st27 === 'applied') {
      c27.className = 'door is-ok';
      var why27 = r.meets27 ? '월 보수 80만원 이상' : (r.daily ? '일용근로자 적용' : (r.longTerm ? '3개월 이상 계속 근로' : '가입자 유지'));
      s27.innerHTML = '가입 <small>' + why27 + '</small>';
    } else if (r.st27 === 'maintained') {
      c27.className = 'door is-ok';
      s27.innerHTML = '유지 <small>경과조치 · 최초 이직 전까지</small>';
    } else if (r.st27 === 'combine') {
      c27.className = 'door is-warn';
      s27.innerHTML = '합산 신청 시 가입 <small>합계 ' + won(r.pay) + ' · 본인 신청</small>';
    } else if (r.st27 === 'senior') {
      c27.className = 'door is-no';
      s27.innerHTML = '제외 <small>65세 이후 신규 고용</small>';
    } else {
      c27.className = 'door is-no';
      s27.innerHTML = '제외 <small>월 보수 80만원 미만</small>';
    }
    var rows27h = '';
    rows27h += gateRow(r.meets27 ? 'ok' : (r.st27 === 'combine' ? 'warn' : 'no'), '월 보수 (비과세 제외)',
      '기본 ' + won(j1.base) + (j1.holidayOn ? ' + 주휴 ' + won(j1.holidayPay) : ' (주휴 없음)') + (r.two ? ' · 두 곳 합계' : '') + (r.gap >= 0 ? ' → 80만원에 ' + won(r.gap) + ' 부족' : ' → 80만원을 ' + won(-r.gap) + ' 초과'),
      r.meets27 ? '80만원 이상' : '80만원 미만');
    if (r.two) {
      rows27h += gateRow(r.pay >= D.LIMIT_2027 && !r.meets27 ? 'warn' : (r.pay >= D.LIMIT_2027 ? 'ok' : 'no'), '두 일자리 합산', won(j1.pay) + ' + ' + won(j2.pay) + ' = ' + won(r.pay),
        r.pay >= D.LIMIT_2027 ? '합산 가능' : '80만원 미만');
    }
    rows27h += gateRow(r.longTerm ? 'ok' : (r.daily ? 'ok' : (r.prior ? 'ok' : 'neutral')), '예외 · 경과조치',
      r.longTerm ? '3개월 이상 계속 근로' : (r.daily ? '일용근로자' : (r.prior ? '2027-01-01 전 가입자 → 최초 이직 전까지 유지' : '3개월 이상·일용·기존 가입자 해당 없음')),
      (r.longTerm || r.daily || r.prior) ? '적용' : '없음');
    rows27.innerHTML = rows27h;

    /* 보험료 상자 */
    $('prem-boxes').innerHTML =
      '<div class="calc-box gr"><span>근로자 — 실업급여 0.9%</span><b>' + won(r.ee) + '</b><i>월 보수 × 0.9%</i></div>' +
      '<div class="calc-box"><span>사업주 — 실업급여 0.9%</span><b>' + won(r.erU) + '</b><i>월 보수 × 0.9%</i></div>' +
      '<div class="calc-box"><span>사업주 — 고용안정·직능 0.25%</span><b>' + won(r.erS) + '</b><i>150인 미만 사업장 기준</i></div>' +
      '<div class="calc-box am"><span>합계 (근로자 + 사업주)</span><b>' + won(r.total) + '</b><i>근로자 + 사업주 부담 합계</i></div>';
    $('prem-note').innerHTML = (r.st27 === 'excluded' || r.st27 === 'senior')
      ? '<b>지금 조건은 2027년 가입 제외</b>라 실제로 낼 보험료는 없어요(0원). 위 금액은 가입됐을 때 기준이에요.'
      : '<b>가입되면</b> 월 보수 ' + won(r.pay) + ' 기준으로 이 금액을 내요. 2027년 실업급여 요율 인상안(각 1.0%)이 공포되면 근로자 <b>' + won(r.eeAn) + '</b> · 사업주 <b>' + won(r.erAn) + '</b>이 돼요. <b>비과세(식대 등)는 보수에서 빼고</b> 계산해요.';

    /* 합산 상자 */
    var cb = $('combine-body');
    if (r.two) {
      var dl = r.deadline;
      var sumOk = r.pay >= D.LIMIT_2027;
      cb.innerHTML =
        '<div class="comb-list">' +
        '<div class="comb-row ' + (sumOk ? 'ok' : 'no') + '"><span class="comb-k">합산액</span><span><b>' + won(j1.pay) + ' + ' + won(j2.pay) + ' = ' + won(r.pay) + '</b>' +
        (sumOk ? ' — 합계가 80만원 이상이라 본인 신청으로 가입할 수 있어요.' : ' — 합계가 80만원에 ' + won(D.LIMIT_2027 - r.pay) + ' 못 미쳐 합산해도 가입되지 않아요.') + '</span></div>' +
        '<div class="comb-row"><span class="comb-k">신청 기간</span><span><b>' + dl.targetLabel + ' 보수 대상 → ' + dl.start + ' ~ ' + dl.end + '</b>' +
        '합산 대상이 되는 달의 다음 달 1일부터 기산해 3개월이 되는 달의 말일까지예요(예고안 제3조의3①).</span></div>' +
        '<div class="comb-row"><span class="comb-k">취득일</span><span>보수 합산액이 80만원 이상이 되는 날부터 피보험자격을 얻어요. 신청 전에 이미 가입돼 있던 사업의 취득일은 그대로 유지돼요(제3조의3②).</span></div>' +
        '<div class="comb-row"><span class="comb-k">유지</span><span>합산 신청자라도 한 사업에서 <b>3개월 이상 계속 근로</b>하면 그 사업의 자격이 유지되고, 한 사업 보수만으로 80만원을 채우면 그 사업만 유지돼요(제11조의2②③).</span></div>' +
        '</div>';
    } else {
      cb.innerHTML = '<div class="comb-list">' +
        '<div class="comb-row"><span class="comb-k">안내</span><span>일자리가 <b>2곳 이상</b>이면 위 <b>일자리 수</b>에서 ‘2곳 이상’을 고르세요. 두 곳의 보수를 합쳐 <b>80만원 이상</b>이면 각각이 80만원 미만이어도 <b>본인 신청</b>으로 가입할 수 있어요(고용보험법 제10조②3호).</span></div>' +
        '<div class="comb-row"><span class="comb-k">기한</span><span>합산 대상이 되는 달의 다음 달 1일부터 3개월이 되는 달의 말일까지 신청해야 해요(예고안 제3조의3①). 예: <b>2027년 1월</b> 대상 → <b>2027-02-01 ~ 2027-04-30</b>.</span></div>' +
        '<div class="comb-row"><span class="comb-k">2026</span><span>2026년에는 보수 합산 제도가 없어요. 일자리마다 주 15시간(월 60시간) 기준으로 따로 판정했어요.</span></div>' +
        '</div>';
    }

    /* 세부 입력 표시 전환 */
    $('jobs2-fields').hidden = !r.two;
    $('combine-month-wrap').hidden = !r.two;
    $('d26-foot').innerHTML = '근거 <b>고용보험법 제10조①2호 · 시행령 제3조①</b>(2026-12-31까지) — 1주 15시간·1개월 60시간 미만 제외. <b>②3개월 이상 계속 근로·일용근로자</b>는 예외.';
    $('d27-foot').innerHTML = '근거 <b>고용보험법 제10조(2027-01-01 시행)</b> · 시행령 개정 <b>예고안</b> 제3조(월 보수 80만원)·제3조의3(보수합산) — <b>공포 전</b>(법제처 심사 완료·차관회의 2026-12-22, 2026-12-23 18:00 공포 기록 없음)';
    setPressed();
  }

  function setPressed() {
    qsa('.opt[data-jobs]').forEach(function (b) {
      var on = b.getAttribute('data-jobs') === state.jobs;
      b.classList.toggle('is-on', on); b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    ['holiday', 'longTerm', 'daily', 'senior', 'prior'].forEach(function (key) {
      qsa('.opt[data-' + key + ']').forEach(function (b) {
        var on = b.getAttribute('data-' + key) === state[key];
        b.classList.toggle('is-on', on); b.setAttribute('aria-checked', on ? 'true' : 'false');
      });
    });
    qsa('.qchip[data-wage]').forEach(function (b) {
      b.setAttribute('aria-pressed', Number(b.getAttribute('data-wage')) === Number(state.wage) ? 'true' : 'false');
    });
    qsa('.qchip[data-hours]').forEach(function (b) {
      b.setAttribute('aria-pressed', Number(b.getAttribute('data-hours')) === Number(state.hours) ? 'true' : 'false');
    });
  }

  /* ── 공유 · 인쇄 ──────────────────────────────────────────────── */
  function todayISO() {
    var d0 = new Date();
    return d0.getFullYear() + '-' + pad2(d0.getMonth() + 1) + '-' + pad2(d0.getDate());
  }
  function shareText() {
    var r = judge(state);
    var d = describe(r);
    var st26 = r.st26 === 'applied' ? '가입' : (r.st26 === 'senior' ? '제외(65세 이후)' : '제외');
    var st27 = r.st27 === 'applied' ? '가입' : (r.st27 === 'maintained' ? '경과조치 유지' : (r.st27 === 'combine' ? '합산 신청 시 가입' : (r.st27 === 'senior' ? '제외(65세 이후)' : '제외')));
    return '[알바보험돋보기] ' + d.main.replace(/<[^>]+>/g, '') + '\n' +
      '입력: 시급 ' + num(state.wage) + '원 · 주 ' + fmt1(state.hours) + '시간 · 일자리 ' + (state.jobs === '2' ? '2곳 이상' : '1곳') + '\n' +
      '월 보수(비과세 제외): ' + won(r.pay) + (r.pay >= D.LIMIT_2027 ? ' (80만원 +' + won(r.pay - D.LIMIT_2027) + ')' : ' (80만원 −' + won(D.LIMIT_2027 - r.pay) + ')') + '\n' +
      '2026 (주 15시간·월 60시간): ' + st26 + '\n' +
      '2027 (월 보수 80만원·시행령 공포 전): ' + st27 + '\n' +
      '월 보험료(가입 시): 근로자 ' + won(r.ee) + ' · 사업주 ' + won(r.er) + '\n' +
      '기준: 확인일 ' + D.CHECK_DATE + ' · 시행령 개정 예고안(공고 2026-357) · ' + SITE_URL + '\n' +
      '고용노동부·근로복지공단 공식 서비스가 아닌 참고용 판정이에요.';
  }

  var toastTimer = null;
  function toast(msg) {
    var t = $('toast');
    if (!t) return;
    t.textContent = msg;
    t.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove('show'); }, 2400);
  }
  var SITE_URL = 'https://hjj33776-lgtm.github.io/alba-insurance/';

  /* ── 체크리스트 (localStorage) ──────────────────────────────── */
  function loadChecks() {
    try {
      var raw = localStorage.getItem(CHECK_KEY);
      var arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch (e) { return []; }
  }
  function saveChecks(arr) {
    try { localStorage.setItem(CHECK_KEY, JSON.stringify(arr)); } catch (e) { /* 저장 안 됨 */ }
  }
  function renderCheckProgress() {
    var n = qsa('.checklist input[type=checkbox]').filter(function (i) { return i.checked; }).length;
    if ($('cl-count')) $('cl-count').textContent = n + ' / ' + CHECK_TOTAL + ' 완료';
    if ($('cl-bar-i')) $('cl-bar-i').style.width = (CHECK_TOTAL ? Math.round(n / CHECK_TOTAL * 100) : 0) + '%';
  }
  function initChecks() {
    var saved = loadChecks();
    qsa('.checklist input[type=checkbox]').forEach(function (cb, i) {
      cb.checked = saved.indexOf(i) !== -1;
      cb.addEventListener('change', function () {
        var arr = [];
        qsa('.checklist input[type=checkbox]').forEach(function (c, j) { if (c.checked) arr.push(j); });
        saveChecks(arr); renderCheckProgress();
      });
    });
    if ($('cl-reset')) $('cl-reset').addEventListener('click', function () {
      qsa('.checklist input[type=checkbox]').forEach(function (c) { c.checked = false; });
      saveChecks([]); renderCheckProgress();
    });
    renderCheckProgress();
  }

  /* ── 입력 연결 ───────────────────────────────────────────────── */
  function bind() {
    ['wage', 'hours', 'wage2', 'hours2'].forEach(function (key) {
      var el = $(key);
      if (!el) return;
      el.addEventListener('input', function () {
        var v = numOr(el.value, 0);
        if (v < 0) v = 0;
        state[key] = v; render();
      });
      el.addEventListener('blur', function () { el.value = state[key]; render(); });
    });
    if ($('combine-month')) $('combine-month').addEventListener('change', function () {
      state.combineMonth = $('combine-month').value || '2027-01'; render();
    });
    qsa('.opt[data-jobs]').forEach(function (b) {
      b.addEventListener('click', function () { state.jobs = b.getAttribute('data-jobs'); render(); });
    });
    ['holiday', 'longTerm', 'daily', 'senior', 'prior'].forEach(function (key) {
      qsa('.opt[data-' + key + ']').forEach(function (b) {
        b.addEventListener('click', function () { state[key] = b.getAttribute('data-' + key); render(); });
      });
    });
    qsa('.qchip[data-wage]').forEach(function (b) {
      b.addEventListener('click', function () { state.wage = Number(b.getAttribute('data-wage')); if ($('wage')) $('wage').value = state.wage; render(); });
    });
    qsa('.qchip[data-hours]').forEach(function (b) {
      b.addEventListener('click', function () { state.hours = Number(b.getAttribute('data-hours')); if ($('hours')) $('hours').value = state.hours; render(); });
    });
    if ($('reset')) $('reset').addEventListener('click', function () {
      state = clone(DEFAULT);
      $('wage').value = state.wage; $('hours').value = state.hours;
      $('wage2').value = state.wage2; $('hours2').value = state.hours2;
      $('combine-month').value = state.combineMonth;
      render(); toast('기본 예시값으로 되돌렸어요');
    });
    if ($('share-btn')) $('share-btn').addEventListener('click', function () {
      var txt = shareText();
      function done() { toast('판정 요약을 복사했어요'); }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(done, function () { fallbackCopy(txt, done); });
      } else fallbackCopy(txt, done);
    });
    ['print-btn', 'print-btn2'].forEach(function (id) {
      if ($(id)) $(id).addEventListener('click', function () { window.print(); });
    });
    qsa('[data-goto-scan]').forEach(function (b) {
      b.addEventListener('click', function () { var f = $('wage'); if (f) f.focus(); });
    });
  }
  function fallbackCopy(txt, done) {
    try {
      var ta = document.createElement('textarea');
      ta.value = txt; ta.style.position = 'fixed'; ta.style.left = '-9999px';
      document.body.appendChild(ta); ta.select(); document.execCommand('copy');
      document.body.removeChild(ta); done();
    } catch (e) { toast('복사가 안 돼요. 길게 눌러 복사해 주세요'); }
  }

  function init() {
    if ($('print-date')) $('print-date').textContent = todayISO();
    if ($('today')) $('today').textContent = todayISO();
    bind();
    initChecks();
    render();
  }

  window.AlbaInsurance = {
    D: D,
    judge: judge,
    pay: function (wage, hours, holiday) { return jobCalc(wage, hours, holiday || 'auto'); },
    state: function () { return clone(state); },
    setState: function (patch) { for (var k in patch) if (Object.prototype.hasOwnProperty.call(patch, k)) state[k] = patch[k]; render(); },
    deadline: deadlineOf,
    describe: function (input) { return describe(judge(input)); },
    shareText: shareText
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
