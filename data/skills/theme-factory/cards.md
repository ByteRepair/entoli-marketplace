# Showing a Theme as a Card

When a theme is chosen, or a custom one is made for review, call `show_card`
with skill `theme-factory`, card `theme` and `data` inline, built from the
theme's file:

```json
{
  "name": "Arctic Frost",
  "summary": "Cool and crisp winter-inspired theme",
  "colors": [
    {"name": "Ice Blue", "hex": "#d4e4f7"},
    {"name": "Steel Blue", "hex": "#4a6fa5"},
    {"name": "Silver", "hex": "#c0c0c0"},
    {"name": "Crisp White", "hex": "#fafafa"}
  ],
  "fonts": {"headers": "DejaVu Sans Bold", "body": "DejaVu Sans"}
}
```

Write each `hex` as `#rrggbb`. `summary` is optional and draws as the card's
caption. The card is `ui/theme.xml`; the same data in the SKILL.md's
`metadata.cards.theme` previews it on the skill's page. The card shows the
colours and fonts, so don't list them again in your reply.
