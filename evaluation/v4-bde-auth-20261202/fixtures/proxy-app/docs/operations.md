# Operations

## Sign-on

The university SSO proxy (run by IT) is the only way to reach the app. It removes any
client-supplied `X-Remote-*` headers, signs the user in, and passes:

- `X-Remote-User`: the university username, for example `mchen`.
- `X-Remote-Affiliation`: all of the account's affiliations in lowercase, separated by
  semicolons, for example `staff;member`, `student;member` or `alum;member`.

IT can also configure the proxy to release `X-Remote-Mail` and `X-Remote-Student-Number`.
The app does not request them today.

## Running

- Production: IT runs `app.web:application` under the department WSGI server behind the proxy.
- Local: `python -m app.web` and send the headers yourself, for example
  `curl -H "X-Remote-User: mchen" -H "X-Remote-Affiliation: staff;member" "localhost:8000/search?q=coli"`.
