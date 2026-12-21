"""Check dashboard search, quick links and theme using guest data only."""
from streamlit.testing.v1 import AppTest
from dashboard import FEATURES

app=AppTest.from_file("cloud.py",default_timeout=90)
def render():
    app.run()
    assert not app.exception,[e.value for e in app.exception]
render()
app.text_input(key="dashboard_search").set_value("primary key")
render()
assert any("primary key" in x.label.lower() for x in app.expander)
app.text_input(key="dashboard_search").set_value("")
render()
app.button(key="home_theme").click()
render()
assert app.session_state["extra_progress"]["settings"]["theme"]=="Dark"
for destination,_,_,tone in FEATURES:
    app.button(key="launch_"+tone).click()
    render()
    assert app.session_state.navigation==destination
    app.button(key="nav_Dashboard").click()
    render()
    print(destination,"passed")
print("PASS")
