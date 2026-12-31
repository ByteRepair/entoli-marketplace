# Showing the Checks as a Card

After saving a GIF, write its checks and show them as the `slack-check` card:

```python
from core.slack_card import write_slack_card

ready = write_slack_card('my.gif', 'slack_check.json', is_emoji=True)
```

`write_slack_card` writes the JSON and prints the `show_card` line to call:
skill `slack-gif-creator`, card `slack-check`, `file` set to
`slack_check.json`. The card (`ui/slack-check.xml`, previewed by
`metadata.cards.slack-check`) shows dimensions, size, frame rate and colors,
each passing or with what to change. `ready` says whether all four pass, the
same verdict `is_slack_ready` gives. Don't repeat the checks in your reply;
send the GIF itself as a file as usual.
