# Connoisseur Companion

**210 rambling restaurant descriptions and 118 food photos, turned into a guide you can search.**

### [Open the website](https://connoisseur-companion-n14n.onrender.com)

[![The home page: a typed restaurant description next to the finished index card, with matching highlights](screenshots/website.jpg)](https://connoisseur-companion-n14n.onrender.com)

No technical knowledge is needed to understand this project. Start with the next section, or open the [plain-English guide](https://connoisseur-companion-n14n.onrender.com/guide.html) on the website.

## The whole project in one minute

Imagine a box with 210 handwritten notes about restaurants and 118 food photos. Lovely to read. Useless if you want to know, right now, where to get good seafood for a fair price.

So we hired six helpers:

| Helper | What it does | Who does the job |
|---|---|---|
| **The reader** | Reads each note and fills in an index card: name, place, food, rating, price and so on | AI |
| **The inspector** | Checks that every card is filled in properly and rejects the ones that are not | Ordinary code |
| **The fixer** | Repairs rejected cards, using the inspector's remarks | AI |
| **The fact-checker** | Goes back to the original note and looks for every fact on the card | Ordinary code |
| **The photo describer** | Looks at each photo and writes down what it shows, so photos can be searched too | AI |
| **The front desk** | Lets a person add, change or delete a card, but always asks "are you sure?" first | You |

Now the messy box is a tidy filing cabinet that anyone can search in a second.

**The most useful lesson:** a neatly filled-in form can still be wrong. On 66 of 210 cards the AI had miscounted the dollar signs, and on four it had copied an example from its instructions ("upscale steakhouse") instead of reading the text. Every one of those cards looked perfect. Only ordinary code that goes back to the original text noticed. So the AI does the reading and writing here, but it never gets to check itself.

## What is here

| Lab | In plain words | The work | The result |
|---|---|---|---|
| **1. Text to tidy records** | An AI turns 210 paragraphs into 210 tidy forms with the same ten boxes | [Notebook](notebooks/M1L1-Extract-Structured-JSON-from-Restaurant-Text-Using-LLMs.ipynb), [screenshot](screenshots/M1L1_structure_for_loop.jpg) | [`structured_restaurant_data.json`](data/structured_restaurant_data.json) |
| **2. Photos to words** | An AI that can see describes 109 recipe photos and 9 photos from a diner's visits | [Notebook](notebooks/M1L2-Process-Multimodal-Data-with-LLMs.ipynb), [screenshot](screenshots/M1L2_caption_all_recipes.jpg) | [`augmented_food_recipe.json`](data/augmented_food_recipe.json), [`augmented_user_review.json`](data/augmented_user_review.json) |
| **3. The front desk** | A menu to look up, add, edit and delete restaurants safely | [Notebook](notebooks/M1L3-Restaurant-Data-Management-UI.ipynb), [screenshot](screenshots/M1L3_new_data_entry_process.jpg), [program](connoisseur/cli.py) | Adding a restaurant takes one pasted paragraph |

Every notebook has been run from top to bottom, with the results saved inside. Notes marked "In plain words" explain each step.

## How well did it work?

| What was measured | Result |
|---|---|
| Cards filled in properly at the first attempt | 210 of 210 |
| Miscounted prices, corrected by the fact-checker | 66 |
| Entries with words that were not in the text, sent back to the AI | 17, of which 11 came back right |
| Facts found in the original text | 94% word for word, 5% in other words, 1% not found |
| Photos described | 118 of 118 |
| Time needed on one ordinary computer | 30 minutes for the texts, 55 for the photos |

### What the AI does not do well

- **Counting.** It miscounted the dollar signs on 66 cards. In the photo descriptions, 3 of the 19 numbers are wrong: it saw four pieces of chicken where there are five. [Count for yourself](https://connoisseur-companion-n14n.onrender.com/photos.html#counting).
- **Mild complaints.** It overlooked "can get quite smoky" and "an expensive night out".
- **Finding the right word.** Now and then it picks an odd label for the food, such as "artichoke".
- **Sticking to what can be seen.** 21 of 109 photo descriptions slip in a word about taste or smell.

Ordinary code catches the miscounted dollar signs. The rest only a person can notice, and that is what the front desk is for.

## Which AI was used?

The course uses AI models on IBM's computers (IBM Granite for text, Meta's Llama for photos). They answer only inside the course's own lab. So the results in this repository were made with two open models running on one ordinary computer without a graphics card:

- **Text:** IBM Granite 4.0 H Tiny, a small sister of the model used in the course
- **Photos:** Qwen3-VL 4B

The notebooks use IBM's models by default, so nothing needs to be changed to run them in the course lab. (That could not be tried out here, because IBM's models do not answer from outside.) They switch to other models only when the settings `LOCAL_LLM_URL` and `LOCAL_VISION_URL` are present, and they print which model answered.

## Try it on your own computer

You need [Python](https://www.python.org/downloads/) 3.10 or newer.

```bash
git clone -b claude/gifted-clarke-hk5a1l https://github.com/SamarthKamat/Big_Project
cd Big_Project
pip install -r requirements.txt
```

The website, with its practice desk, on http://localhost:8000:

```bash
uvicorn api.main:app
```

The front desk in your terminal:

```bash
python -m connoisseur.cli
```

The automated tests, which need no AI:

```bash
python -m unittest discover -s tests
```

## Let a real AI fill in the form

Without a key, "Add a restaurant" uses a simple built-in reader that follows fixed rules. It says so on the screen. With a key from an AI provider, an AI does it instead. Here is how with Google Gemini, which has a [free plan](https://ai.google.dev/gemini-api/docs/pricing):

1. Create a key on [Google's key page](https://aistudio.google.com/apikey).
2. In the Render dashboard, open `connoisseur-companion-api`, choose **Environment** and add three settings:

   | Setting | Value |
   |---|---|
   | `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
   | `LLM_MODEL` | `gemini-3.6-flash` |
   | `LLM_API_KEY` | your key |

3. Save and let it deploy. After a minute or two, the line at the top of the practice desk names the new reader.

Other providers work the same way:

| Service | Settings |
|---|---|
| IBM watsonx, as in the course | `WATSONX_APIKEY`, `WATSONX_PROJECT_ID` (and `WATSONX_URL` outside the Dallas region) |
| Groq, OpenRouter, Ollama on your own computer, and others with an "OpenAI-compatible" address | `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` |

Never write a key into the code or a notebook. Model names change now and then; the one above is from December 2026. The connection was tested with IBM Granite on our own computer, not with Google's service.

## How it is put online

Two free services on [Render](https://render.com), described in [`render.yaml`](render.yaml):

- **The website** is a set of plain files. It is always awake.
- **The practice desk** is a small Python program. On the free plan it falls asleep when nobody uses it, so the first visitor waits up to a minute.

Visitors get a private practice copy of the data. The original files are never changed by the website.

If the website ever moves to a new address, enter that address as `ALLOWED_ORIGINS` under **Environment** in `connoisseur-companion-api`. Otherwise the practice desk will not talk to it.

**After changing the code**, open each of the two services in the Render dashboard and choose **Manual Deploy > Deploy latest commit**. Render does not notice changes by itself here, because the services use the public address of this repository. It will once you [connect your GitHub account](https://render.com/docs/github) and select the repository there.

## What is in the folders

| Folder | Contents |
|---|---|
| `notebooks/` | The three completed labs, with their results |
| `screenshots/` | The three screenshots the course asks for, and one of the website |
| `data/` | The finished data. `data/raw/` holds the original files from the course |
| `connoisseur/` | The program itself: the reader, inspector, fixer, fact-checker and front desk |
| `api/` | The website's back office |
| `site/` | The website |
| `scripts/` | Small tools that prepare the website from the data |
| `tests/` | 84 automated tests |

<details>
<summary>For developers: rebuilding the website after the data changes</summary>

```bash
python scripts/find_places.py               # looks up new places on the map
python scripts/build_site_data.py           # writes site/data and fills in the numbers on the pages
python -m scripts.build_notebook_pages      # needs: pip install nbconvert pillow
```

</details>

## Good to know

- The descriptions, ratings, reviews and photos are practice data from the course. A few cards carry the names of famous restaurants, such as The French Laundry and Chez Panisse, but what they say is not a real review.
- Lab 3 is built from its overview in the course: a menu, new entries through the AI pipeline, a confirmation step for every change, and unit tests that imitate a person typing.

## Credits

- Labs, notebooks, practice texts and photos: [IBM Skills Network](https://skills.network), by [Jianping Ye](https://www.linkedin.com/in/jianping-ye/), Apache 2.0 licence.
- Place positions: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). County outlines: US Census Bureau.
- Fonts: Caprasimo, Courier Prime and Atkinson Hyperlegible Next, SIL Open Font License (texts in `site/fonts/`).
