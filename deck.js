// iOS 10 Safari에서 가로형 버튼과 모니터 조절 화면을 표시한다.
(function (pages, settings, kinds) {
  var body = document.body;
  if (location.href !== 'about:blank' || !body) return false;
  if (body.childNodes.length && !(body.childNodes.length === 1 &&
      body.firstChild.id === 'ipadDeckTest') && body.id !== 'usbDeck') return false;
  if (window.deckTimer) clearInterval(window.deckTimer);
  body.innerHTML = '';
  body.id = 'usbDeck';
  document.head.innerHTML = '<meta name="viewport" content="width=device-width,initial-scale=1">';
  function el(parent, tag, text) {
    var node = document.createElement(tag);
    node.textContent = text || '';
    parent.appendChild(node);
    return node;
  }
  el(document.head, 'style', [
    '*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}',
    'body{margin:0;background:#0c121b;color:#eff5ff;font:20px -apple-system,sans-serif;padding:2vh 2vw;-webkit-user-select:none;overflow:hidden}',
    'header,section,article{display:flex;align-items:center}header{height:10vh;justify-content:space-between}',
    'button{background:#1c293a;color:inherit;border:1px solid #344359;border-radius:16px;font:600 2.8vh -apple-system;touch-action:manipulation}',
    'button:active{background:#355071;transform:scale(.96)}header button{padding:0 1.45vw;min-height:44px;height:6.6vh;color:#cde0fa;font-size:1.8vw;border-radius:12px;margin-right:.7vw;white-space:nowrap}',
    'header button.selected{background:#70ebce;color:#10232b;border-color:#70ebce}',
    'header b,small{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}header b{flex:1;text-align:center;font-size:2vw}small{max-width:15vw;margin-left:1vw}',
    'small{color:#70ebce;font-size:2.3vh}section{flex-wrap:wrap;align-content:flex-start;margin-top:1vh}',
    'section>button{width:19%;height:calc(33.333% - 10px);margin:5px .5%;background:linear-gradient(145deg,#223248,#172130)}',
    'strong{display:block;color:#91bcff;font-size:7vh;margin-bottom:1.6vh}',
    'section>button span,section>button strong{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    'button.media strong{color:#77e5ca}button.page strong{color:#ffd08d}',
    'article{width:100%;height:calc(50% - 20px);background:#182334;border-radius:20px;margin:10px 0;padding:3vw;justify-content:space-between}',
    'article button{height:11vh;min-width:8vw;font-size:4vh}article button:last-child{font-size:2.7vh;padding:1vw}',
    'label{width:17vw;font-weight:600}label strong{font-size:5vh;color:#70ebce;margin:1vh 0}',
    'input{width:32vw;height:12vh}input::-webkit-slider-thumb{transform:scale(1.35)}',
    '#volumeBox{position:fixed;top:16%;left:12%;width:76%;display:flex;align-items:center;padding:16px 22px;background:#162638;border:1px solid #59988f;border-radius:22px;box-shadow:0 12px 36px #0009;z-index:2}',
    '#volumeBox label{width:auto;font-size:2.1vw}#volumeBox b{min-width:8vw;text-align:center;color:#70ebce;font-size:3vw}',
    '#volumeBox button{height:48px;width:48px;font-size:28px;margin-left:10px}',
    '#volumeBox input{-webkit-appearance:none;flex:1;min-width:0;height:60px;margin:0 2vw;background:transparent}',
    '#volumeBox input::-webkit-slider-runnable-track{height:10px;border-radius:5px;background:#415770}',
    '#volumeBox input::-webkit-slider-thumb{-webkit-appearance:none;width:38px;height:38px;margin-top:-14px;border-radius:50%;background:#70ebce;transform:none;box-shadow:0 2px 8px #0006}'
  ].join(''));
  var header = el(body, 'header'), home = el(header, 'button', '⌂  홈');
  var groups = {app: [], web: [], keys: [], folder: [], page: []};
  Object.keys(pages).forEach(function (name) {
    if (name !== '홈') groups.page.push([name, '▤', 'page', name]);
    pages[name].forEach(function (item) {
      if (item && item[2] === 'tap') groups[kinds[item[3]]].push(item);
    });
  });
  var tabs = {home: home};
  var labels = {app:'앱', web:'웹', keys:'단축키', folder:'폴더', page:'메뉴', display:'화면 조절'};
  Object.keys(labels).forEach(function (key) {
    tabs[key] = el(header, 'button', labels[key]);
    click(tabs[key], function () {
      if (key === 'display') page('화면 조절');
      else page(null, key, 0);
    });
  });
  var title = el(header, 'b'), status = el(header, 'small', '● USB'), area = el(body, 'section');
  // iOS 10의 vh에는 Safari 도구 막대에 가려진 영역도 포함된다.
  function fitDeck() {
    area.style.height = Math.floor(window.innerHeight - area.getBoundingClientRect().top - 12) + 'px';
  }
  window.onresize = fitDeck;
  fitDeck();
  var queue = [], last = Date.now(), active, controls = {};
  function click(button, fn) {
    button.onclick = function (e) { if (e.isTrusted) fn(); };
  }
  function push(key, value) {
    if (Date.now()-last > 3000 || queue.length >= 32) {
      status.textContent = '연결 확인';
      return;
    }
    // 손가락 이동 중에는 아직 전송하지 않은 마지막 음량만 교체한다.
    if (key === 'volume' && queue.length && queue[queue.length-1][0] === key) queue.pop();
    queue.push([key, value]);
  }
  var box = el(body, 'div'), volumeLabel = el(box, 'label', '앱 음량');
  var volume = el(box, 'input'), readout = el(box, 'b'), close = el(box, 'button', '×');
  var hideTimer, dragging = false;
  box.id = 'volumeBox';
  volume.type = 'range';
  volumeLabel.htmlFor = volume.id = 'volume';
  volume.min = 0; volume.max = 100; volume.step = 1;
  close.setAttribute('aria-label', '음량 창 닫기');
  function hideVolume() {
    clearTimeout(hideTimer);
    dragging = false;
    box.style.display = 'none';
  }
  function scheduleHide() {
    clearTimeout(hideTimer);
    if (!dragging) hideTimer = setTimeout(hideVolume, 4000);
  }
  click(close, hideVolume);
  volume.ontouchstart = function () { dragging = true; clearTimeout(hideTimer); };
  volume.ontouchend = volume.ontouchcancel = function () { dragging = false; scheduleHide(); };
  volume.oninput = volume.onchange = function (e) {
    if (!e.isTrusted) return;
    readout.textContent = volume.value+'%';
    push('volume', +volume.value);
    scheduleHide();
  };
  function control(key, name, step) {
    var row = el(area, 'article'), label = el(row, 'label', name);
    if (!settings[key]) { el(row, 'span', '지원되지 않음'); return; }
    var data = settings[key], number = el(label, 'strong');
    var minus = el(row, 'button', '−'), slider = el(row, 'input');
    var plus = el(row, 'button', '+'), reset = el(row, 'button', '초기화');
    label.htmlFor = slider.id = key;
    slider.type = 'range';
    slider.min = data[0]; slider.max = data[1]; slider.step = 1;
    function show(v) {
      slider.value = v;
      number.textContent = key === 'gamma' ? (slider.value/100).toFixed(2)+'×' : slider.value;
    }
    controls[key] = show;
    show(data[2]);
    slider.oninput = function () { show(slider.value); };
    slider.onchange = function (e) { if (e.isTrusted) push(key, +slider.value); };
    function adjust(delta) { show(+slider.value + delta); push(key, +slider.value); }
    click(minus, function () { adjust(-step); });
    click(plus, function () { adjust(step); });
    click(reset, function () { push(key, 'reset'); });
  }
  function page(name, group, offset) {
    hideVolume();
    active = name;
    window.deckPage = name;
    var selected = group || (name === '홈' ? 'home' : name === '화면 조절' ? 'display' : 'page');
    Object.keys(tabs).forEach(function (key) {
      tabs[key].className = key === selected ? 'selected' : '';
    });
    title.textContent = group || name === '홈' ? 'iPad Deck' : name;
    area.innerHTML = '';
    if (name === '화면 조절') {
      control('brightness', '화면 밝기', 5);
      control('gamma', '감마 보정', 5);
      return;
    }
    var items = group ? groups[group] : pages[name];
    if (group && !items.length) el(area, 'p', '등록된 버튼이 없습니다.');
    if (group && items.length > 15) {
      var count = Math.ceil(items.length / 14);
      title.textContent = labels[group] + ' ' + (offset / 14 + 1) + ' / ' + count;
      items = items.slice(offset, offset + 14);
      items.push([offset + 14 < groups[group].length ? '다음 페이지' : '처음으로', '➜', 'more']);
    }
    items.forEach(function (item, i) {
      var b = el(area, 'button');
      if (!item) { b.disabled = true; b.style.visibility = 'hidden'; return; }
      b.className = item[2] === 'page' ? 'page' : name === '홈' && i >= 5 ? 'media' : '';
      var icon = el(b, 'strong', item[1]);
      if (item[4]) {
        var rgb = parseInt(item[4].slice(1), 16);
        b.style.background = item[4];
        b.style.color = icon.style.color = ((rgb >> 16)*299 + ((rgb >> 8)&255)*587 +
          (rgb&255)*114 > 150000) ? '#101722' : 'white';
      }
      el(b, 'span', item[0]);
      click(b, function () {
        if (item[2] === 'page') page(item[3]);
        else if (item[2] === 'more') page(null, group, (offset + 14) % (count * 14));
        else push('tap', item[3]);
      });
    });
  }
  click(home, function () { page('홈'); });
  window.deckPoll = function (reply) {
    last = Date.now();
    if (reply.length) status.textContent = '● '+reply[0];
    if (reply[1] === 'volume' || reply[1] === 'level') {
      if (reply[1] === 'volume') box.style.display = 'flex';
      if (!dragging && !queue.some(function (item) { return item[0] === 'volume'; })) {
        volume.disabled = reply[2] === null;
        volume.value = reply[2] === null ? 0 : reply[2];
        readout.textContent = volume.disabled ? reply[0] : volume.value+'%';
      }
      scheduleHide();
    } else if (reply.length === 3) {
      settings[reply[1]][2] = reply[2];
      if (active === '화면 조절') controls[reply[1]](reply[2]);
    } else if (reply.length) hideVolume();
    return queue.shift() || [];
  };
  window.deckTimer = setInterval(function () {
    if (Date.now()-last > 3000) { queue = []; hideVolume(); status.textContent = 'USB 끊김'; }
  }, 1000);
  page(Object.prototype.hasOwnProperty.call(pages, window.deckPage) ? window.deckPage : '홈');
  return true;
})
