from streamlit.testing.v1 import AppTest
import app
a=AppTest.from_file('cloud.py',default_timeout=90)
for name in app.PAGES:
    a.session_state.navigation=name
    a.run()
    assert not a.exception,(name,a.exception)
    assert not any(t.label in {'Owner password','Password','Username'} for t in a.text_input)
    if name in ['Admin Workspace','Study Profile','Feedback']:
        assert any("local edition" in x.value for x in a.info)
    if name=='Performance Predictor':
        assert not a.error
    print(name,'passed',flush=True)
