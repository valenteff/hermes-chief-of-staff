# Contributing

Start with a reproducible scenario and a small test. Use synthetic measurements and temporary directories. Please keep the offline engine free of provider dependencies.

```sh
python3 -m unittest discover -s tests -v
python3 demo.py
```

Edit examples/build.py to change the sample profiles and regenerate them with `python3 examples/build.py`. Keep the plugin's LICENSE and NOTICE synchronized with the root copies. Include relevant attribution for imported code and identify modifications.

In a pull request, explain the behavior change, what you tested, what remains unverified and whether the change touches a permission boundary. Never submit production logs, private identifiers, tokens, real project data or private configuration. Contributions are provided under the repository's Apache-2.0 license unless explicitly agreed otherwise.
