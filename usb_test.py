# iOS 10 Safari 빈 페이지의 실제 터치 횟수를 USB로 확인한다.
import asyncio
import json
import plistlib
import uuid

from pymobiledevice3.lockdown import create_using_usbmux

BUTTON = """
(function(){
 if(location.href !== 'about:blank' || !document.body || document.body.childNodes.length) return false;
 var b = document.createElement('button');
 b.style.cssText = 'position:fixed;top:15%;left:10%;width:80%;height:70%;background:#104638;color:white;font-size:56px;border:0;border-radius:32px';
 b.id = 'ipadDeckTest';
 b.textContent = 'USB TEST · 0';
 var n = 0;
 b.addEventListener('touchstart',function(e){
   if(e.isTrusted) b.textContent = 'USB TEST · ' + (++n);
 });
 document.body.appendChild(b);
 return true;
})()
"""
COUNT = """location.href === 'about:blank' &&
 document.getElementById('ipadDeckTest').textContent"""


async def inspect_page(s, run):
    cid = str(uuid.uuid4()).upper()

    # iOS 10은 검사기 메시지를 두 겹의 plist로 전송한다.
    async def send(name, **args):
        args['WIRConnectionIdentifierKey'] = cid
        msg = dict(__selector='_rpc_' + name + ':', __argument=args)
        await s.send_plist(dict(WIRFinalMessageKey=plistlib.dumps(msg, fmt=plistlib.FMT_BINARY)))

    async def receive(key):
        while True:
            data = bytearray()
            while True:
                frame = await asyncio.wait_for(s.recv_plist(), 6)
                if 'WIRFinalMessageKey' in frame:
                    data.extend(frame['WIRFinalMessageKey'])
                    break
                data.extend(frame['WIRPartialMessageKey'])
            args = plistlib.loads(data)['__argument']
            if key in args:
                return args

    await send('reportIdentifier')
    apps = (await receive('WIRApplicationDictionaryKey'))['WIRApplicationDictionaryKey']
    safari = [k for k, v in apps.items()
              if v.get('WIRApplicationBundleIdentifierKey') == 'com.apple.mobilesafari']
    if len(safari) != 1:
        raise SystemExit('Open Safari')
    # iOS 10은 Safari 탭을 별도 웹 콘텐츠 프로세스에 등록한다.
    blank = []
    pending = {app for app, info in apps.items()
               if app == safari[0] or info.get('WIRHostApplicationIdentifierKey') == safari[0]}
    for app in pending:
        await send('forwardGetListing', WIRApplicationIdentifierKey=app)
    while pending:
        listing = await receive('WIRListingKey')
        app = listing.get('WIRApplicationIdentifierKey')
        if app not in pending:
            continue
        pending.remove(app)
        pages = listing['WIRListingKey']
        blank.extend((app, v['WIRPageIdentifierKey']) for v in pages.values()
                     if v.get('WIRURLKey') == 'about:blank')
    print('Safari about:blank:', len(blank))
    if len(blank) != 1:
        raise SystemExit('Open exactly one about:blank')
    target = dict(WIRApplicationIdentifierKey=blank[0][0], WIRPageIdentifierKey=blank[0][1],
                  WIRSenderKey=str(uuid.uuid4()).upper())
    await send('forwardSocketSetup', **target, WIRAutomaticallyPause=False)

    async def evaluate(seq, expression):
        cmd = dict(id=seq, method='Runtime.evaluate',
                   params=dict(expression=expression, returnByValue=True))
        await send('forwardSocketData', **target, WIRSocketDataKey=json.dumps(cmd).encode())
        while True:
            reply = json.loads((await receive('WIRMessageDataKey'))['WIRMessageDataKey'])
            if reply.get('id') == seq:
                if 'error' in reply:
                    raise SystemExit(reply['error']['code'])
                return reply['result']['result'].get('value')

    await run(evaluate)


async def touch_test(evaluate):
    if await evaluate(1, BUTTON) is not True:
        raise SystemExit('Not an empty page. Reload about:blank.')
    last = None
    for seq in range(2, 602):
        value = await evaluate(seq, COUNT)
        if not isinstance(value, str) or not value.startswith('USB TEST · '):
            raise SystemExit('Test page closed')
        count = int(value.split()[-1])
        if count != last:
            print('USB touch:', count, flush=True)
            last = count
        if count >= 3:
            return
        await asyncio.sleep(0.4)
    raise SystemExit('Touch timeout')


async def connect(run=touch_test):
    async with await create_using_usbmux(autopair=False, connection_type='USB') as device:
        if device.product_type != 'iPad3,4' or not device.paired:
            raise SystemExit('Expected paired iPad3,4')
        async with await device.start_lockdown_service('com.apple.webinspector') as service:
            await inspect_page(service, run)


async def main():
    async with asyncio.timeout(300):
        await connect()


if __name__ == '__main__':
    asyncio.run(main())
