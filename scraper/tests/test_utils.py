from ted2zim.utils import has_argument


def test_has_argument():
    args = ["--topics", "science", "--name=ted", "--debug"]
    assert has_argument("topics", args)
    assert has_argument("name", args)
    assert not has_argument("playlist", args)
