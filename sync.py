import json, os, re, sys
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
    result = {}
    for week in (0,7):
        start = monday + timedelta(days=week)
        end = start + timedelta(days=4)
        params = dict(KEY=key,Type='json',ATPT_OFCDC_SC_CODE='M10',SD_SCHUL_CODE=code,
                      TI_FROM_YMD=start.strftime('%Y%m%d'),TI_TO_YMD=end.strftime('%Y%m%d'),pSize=1000)
        days = {(start+timedelta(days=i)).strftime('%Y%m%d') for i in range(5)}
        for page in range(1,11):
            query = urlencode(dict(params,pIndex=page))
            with urlopen('https://open.neis.go.kr/hub/hisTimetable?'+query,timeout=25) as res:
                data = json.load(res)
            if data.get('RESULT',{}).get('CODE')=='INFO-200':
                break
            head, body = data['hisTimetable']
            for row in body['row']:
                g,c,d,p = [str(row[x]) for x in ('GRADE','CLASS_NM','ALL_TI_YMD','PERIO')]
                if g in ('1','2','3') and c in list('123456') and d in days and p in list('1234567'):
                    result.setdefault(g+'-'+c,{}).setdefault(d,{})[p]=row['ITRT_CNTNT']
            if int(head['head'][0]['list_total_count'])<=1000*page:
                break
    Path('schedule.json').write_text(json.dumps(dict(monday=str(monday),classes=result),ensure_ascii=False,sort_keys=True))

if __name__=='__main__':
    try:
        update()
    except Exception:
        sys.exit('나이스 조회 실패. 인증키와 학교 코드, 나이스 서비스 상태를 확인하세요.')
