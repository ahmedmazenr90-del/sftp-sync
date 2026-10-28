import datetime as dt
from sftpsync.presentation import server_choices,server_label,job_label,local_time,history_display


def test_names_and_selector_keep_ids_internal_even_with_duplicate_names():
    servers=[{'id':'hidden-a','name':'Oracle B2B','host':'one'}, {'id':'hidden-b','name':'Oracle B2B','host':'two'}]
    choices=server_choices(servers)
    assert choices=={'Oracle B2B':'hidden-a','Oracle B2B (2)':'hidden-b'}
    assert 'hidden-a' not in str(list(choices))
    assert server_label({'id':'hidden-c','host':'legacy.example'})=='legacy.example'


def test_local_time_is_readable_and_respects_timezone():
    zone=dt.timezone(dt.timedelta(hours=3))
    assert local_time('2026-10-28T19:33:50.855637+00:00',zone)=='28-Oct-2026 10:33:50 PM'


def test_history_hides_ids_and_hash_but_preserves_raw_audit():
    raw={'id':123,'at':'2026-10-28T19:33:50+00:00','job':'hidden-id','event':'transferred','detail':'{"source":"test.txt","target":"test_2026-10-28_19-33-50_UTC.txt","sha256":"secret-hash","mode":"move"}'}
    view=history_display(raw,{'hidden-id':{'name':'B2B Download'}})
    assert view['job']=='B2B Download'
    assert view['detail']=='Moved: test.txt → test_2026-10-28_19-33-50_UTC.txt'
    assert 'hidden-id' not in str(view) and 'secret-hash' not in str(view)
    assert raw['job']=='hidden-id' and 'secret-hash' in raw['detail']
    assert history_display(raw,{})['job']=='Removed job'
