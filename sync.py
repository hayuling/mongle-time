import time, json, os, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.request import urlopen
from urllib.parse import urlencode
from pathlib import Path

def update():
    key = os.environ.get('NEIS_KEY','').strip()
    code = os.environ.get('SCHOOL','').strip()
    if not key or not re.fullmatch(r'[0-9]{7}',code):
        sys.exit('GitHub Actions secrets에 NEIS_KEY와 SCHOOL(학교 코드 7자리)을 등록하세요.')
    today = datetime.now(ZoneInfo('Asia/Seoul')).date()
    monday = today - timedelta(days=today.weekday())
    march = today.replace(year=today.year-(today.month<3),month=3,day=1)
    first = march - timedelta(days=march.weekday())
    file = Path('schedule.json')
    old = json.loads(file.read_text()) if file.exists() else {}
    result = old.get('classes',{}) if old.get('first')==str(first) else {}
    changes = old.get('changes',{}) if old.get('first')==str(first) else {}
    for week in range(0,(monday-first).days+8,7):
        start = first + timedelta(days=week)
        if result and start<monday-timedelta(days=7) and str(start)<old.get('monday','') and old.get('first')==str(first):
            continue
        end = start + timedelta(days=4)
        params = dict(KEY=key,Type='json',ATPT_OFCDC_SC_CODE='M10',SD_SCHUL_CODE=code,
                      TI_FROM_YMD=start.strftime('%Y%m%d'),TI_TO_YMD=end.strftime('%Y%m%d'),pSize=1000)
        days = {(start+timedelta(days=i)).strftime('%Y%m%d') for i in range(5) if start+timedelta(days=i)>=march}
        fresh = {}
        for page in range(1,11):
            query = urlencode(dict(params,pIndex=page))
            for attempt in range(4):
                try:
                    with urlopen('https://open.neis.go.kr/hub/hisTimetable?'+query,timeout=25) as res:
                        data = json.load(res)
                    if 'hisTimetable' in data or data.get('RESULT',{}).get('CODE')=='INFO-200':
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(2**attempt)
            else:
                sys.exit(f'{start} 나이스 조회 실패')
            if data.get('RESULT',{}).get('CODE')=='INFO-200':
                break
            head, body = data['hisTimetable']
            for row in body['row']:
                g,c,d,p = [str(row[x]) for x in ('GRADE','CLASS_NM','ALL_TI_YMD','PERIO')]
                if g in ('1','2','3') and c in list('123456') and d in days and p in list('1234567'):
                    fresh.setdefault(g+'-'+c,{}).setdefault(d,{})[p]=row['ITRT_CNTNT']
            if int(head['head'][0]['list_total_count'])<=1000*page:
                break
        else:
            sys.exit('조회 페이지 한도 초과')
        for group, records in fresh.items():
            saved = result.setdefault(group,{})
            for day, subjects in records.items():
                if day in saved:
                    original = changes.get(group,{}).get(day, saved[day])
                    if original != subjects:
                        changes.setdefault(group,{})[day] = original
                    elif day in changes.get(group,{}):
                        del changes[group][day]
                saved[day] = subjects
    file.write_text(json.dumps(dict(first=str(first),monday=str(monday),classes=result,changes=changes),ensure_ascii=False,sort_keys=True))

if __name__=='__main__':
    try:
        update()
    except Exception:
        sys.exit('나이스 조회 실패. 인증키와 학교 코드, 나이스 서비스 상태를 확인하세요.')
