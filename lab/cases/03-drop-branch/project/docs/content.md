# Plants and news

## Add a plant

Add a line to `data/plants.json`. The page, the filters and the drawing follow from it.

| Field | Example | Notes |
|---|---|---|
| `code` | `"1038"` | The article number in the till. Without a match the plant shows as sold out |
| `name` | `"Hart's tongue fern"` | The address of the page comes from this, so a new name breaks old links |
| `latin` | `"Asplenium scolopendrium"` | |
| `category` | `"fern"` | tree, fruit, shrub, climber, perennial, fern, grass or herb |
| `light` | `["part", "shade"]` | sun, part, shade. More than one is fine |
| `height` | `60` | In cm, fully grown |
| `flowers` | `[6, 7]` | Months, or `[]` |
| `evergreen` | `true` | |
| `price` | `850` | In pence |
| `colour` | `"#4d8a4a"` | For the drawing |
| `text` | | Two sentences, as you would say it in the shop |

`npm run build` tells you if something is missing.

## Write a news post

Add a file to `content/news/`. The file name becomes the address. It starts with a title, a date and your name, see the other ones.

We write Markdown, but only headings, lists, bold text and links work.

## Opening hours

Change `data/hours.json`. Customers can only pick days when we are open, so do it before the holidays.
