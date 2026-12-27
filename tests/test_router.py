"""Which engine gets a Dr. Krishi question."""
import pytest

from chashibondhu.web.drkrishi_tools import intents
from chashibondhu.web.router import use_handbook

HANDBOOK = ["আলুতে কী সার দেব?", "alute ki sar dibo", "Which fertilizer for potato?", "আলু কখন লাগাব?",
            "টমেটোর রোগ হলে কী করব", "mustard sowing time", "বৃষ্টি হলে সার দেওয়া যাবে?"]
NOT_HANDBOOK = ["ঢাকায় কাল বৃষ্টি হবে?", "কখন সেচ দেব?", "জুলাই মাসে সাধারণত কত বৃষ্টি হয়?",
                "How will next month be in Bogura?", "আমার এলাকায় এখন কী রোগ ছড়াচ্ছে?", "হ্যালো"]


@pytest.mark.parametrize("q", HANDBOOK)
def test_goes_to_handbook(q):
    assert use_handbook(q, intents(q, False))


@pytest.mark.parametrize("q", NOT_HANDBOOK)
def test_stays_with_dr_krishi(q):
    assert not use_handbook(q, intents(q, False))


def test_photo_and_follow_up():
    assert not use_handbook("সার কী দেব", intents("সার কী দেব", True))
    book = [{"role": "assistant", "payload": {"fosholi": [{}]}}]
    assert use_handbook("আর কতটুকু?", ["general"], book)
    assert not use_handbook("আর কতটুকু?", ["general"], [{"role": "assistant"}])
