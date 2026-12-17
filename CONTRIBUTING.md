# Contributing

Use fictional cutover evidence. Check out [Go/No-Go v1.0.0](https://github.com/iamsamrz/network-cutover-go-no-go/releases/tag/v1.0.0) next to this repository and run:

```sh
python3 -m unittest discover -s tests -v
python3 -m pip install 'coverage==7.15.4'
python3 -m coverage erase
python3 -m coverage run -m unittest discover -s tests
python3 -m coverage combine
python3 -m coverage report --fail-under=95
```

Set `CUTOVER_ENGINE` to the path of the released engine if it lives outside the default sibling checkout. CI runs Python 3.9 and 3.14 and requires at least 95% combined line and branch coverage. Record user-facing changes under [Unreleased](CHANGELOG.md#unreleased).
