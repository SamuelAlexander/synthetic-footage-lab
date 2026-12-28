# Synthetic footage that follows your script

Stage plain figures in Blender, let a video model paint real-looking people over them, and test your camera app on it: $1 for 5 seconds.

**Author:** Samuel Alexander  
**Tools:** Blender 5.2, Python with `uv`, ffmpeg, HappyWan and Muse Image 2 through Runway's API  
**Difficulty:** Intermediate  
**Cost:** the layout is free; my painted clips cost $0.40 to $2.42 each  
**Status:** work in progress, last updated 27 December 2026. The models change every month, and so will this page

![Two pictures side by side, playing in step. Left, plain colored figures walk through gray ticket gates. Right, the same walk with real-looking people in a station, with blue boxes on their heads. Two people pass on a single ticket and a red label says so](images/idea.gif)

*Left: my layout, free. Right: the painted clip, $1.65, with the output of my gate counter running on a Qualcomm IQ-9075 board. The boxes and the alert are the app's own, drawn over the clip from its log. The people and the station are AI-generated, and the tickets are simulated.*

## The problem

I needed a clip of two people going through a ticket gate on a single ticket. I can't film that in a station. Stock clips are no help either: Pexels, for example, [doesn't allow](https://www.pexels.com/license/) showing identifiable people in a bad light (undated, read 26 December 2026), and calling somebody a fare dodger does that. And the people I had rendered myself looked staged.

Asking a video model for the scene gets you *a* gate and *some* people. It doesn't get you the second person 0.6 m behind the first, passing the line at 3.46 s, seen from a camera 3.2 m up. My app counts tickets against heads, so it needs exactly that.

So I split the work:

- **Blender owns the camera, the paths and the clock.** Plain figures, flat colors, no effort on looks. I know where everybody is in every frame.
- **The video model owns the looks.** It gets the layout as a reference video and paints people, clothes, floor and light over it.

```mermaid
flowchart TD
    A["Scene file: who, where, when"] --> B["Blender"]
    B --> C["Layout: plain reference clip"]
    B --> D["Truth: boxes and event times"]
    S["A sheet for every person"] --> E
    C --> E["Video model paints the take"]
    E --> F["Check the take"]
    D --> F
    F --> G["Run the app on it"]
```

The words I use from here:

- The **layout** is the plain render, and a **take** is what the video model sends back.
- The **truth** is the list of boxes and event times that Blender writes along with the layout.
- The **app** is the program you want to show or try. It watches the clip and decides something, like "two people, one ticket". Its **detector** is the part that draws boxes around people or things. If you only need the footage, skip whatever I say about apps.

## Set up

1. [Blender](https://www.blender.org/download/) 5.x. I use 5.2.5 on a Mac with an M1 Pro. Linux should work, but I haven't tried it.
2. [uv](https://docs.astral.sh/uv/), [ffmpeg](https://ffmpeg.org/download.html) and Python 3.9 or newer. On a Mac with [Homebrew](https://brew.sh/): `brew install uv ffmpeg`. The Python scripts bring their own packages.
3. For the paid step only: a key for [Runway's API](https://docs.dev.runwayml.com/guides/setup/) in `RUNWAYML_API_SECRET`. The smallest purchase is $10 (read 26 December 2026).

```bash
git clone https://github.com/SamuelAlexander/synthetic-footage-lab.git
cd synthetic-footage-lab
```

## Step 1: write the beats, then stage them

Write down who does what, to a tenth of a second. For the example: a customer walks up to a counter with a parcel, it touches the counter at 2.9 s, the hands let go at 3.1 s, 5 seconds in all. Something should move from the first frame, and the camera should sit close enough that a viewer knows where to look.

A scene is a short Python file. This is the part of [`examples/counter.py`](examples/counter.py) that puts the people in:

```python
clerk = Figure("clerk", (.15, .30, .85), 1.76, 1.04)            # name, color, height in meters, build
customer = Figure("customer", (.95, .78, .10), 1.68, .97, long_hair=True)
way = Walk([(0, 2.2, V((.3, -3.1, 0)), V((.3, -.72, 0)))])      # from 0 to 2.2 s, from here to there
camera((2.7, -3.0, 2.5), (.05, -.35, .95), 27)                  # position, target, lens in mm
```

A scene also needs `step(t)`, which poses everybody at time t. `events` holds the times that matter, and `DUR` sets the length in seconds. `python3 scripts/layout.py --help` lists the helpers. Copy `examples/counter.py` to start.

Look at a single frame first, then render all of it:

```bash
scripts/layout.sh examples/counter.py out/counter --still 2.9
scripts/layout.sh examples/counter.py out/counter
```

![Plain layout of a counter. A yellow figure walks in with a parcel and sets it down in front of a blue figure. Boxes follow the customer, the clerk and the parcel](images/example.gif)

*What the second command gives you. The boxes come from `truth.json`, and they are exact, because Blender drew the scene.*

The very first still takes about a minute, because it builds the hands and keeps them. The next took 5 seconds, and all 120 frames 3.5 minutes on a busy Mac. You get:

- `ref.mp4`, the layout as a clip, for the video model.
- `sheet.jpg`, a page of small frames with boxes, for you.
- `truth.json`, for your code. Boxes are left, top, right, bottom, as fractions of the picture, and they cover only the part you can see:

```
"events": [{"name": "parcel_down", "who": "customer", "t": 2.9}]
"frames": [..., {"t": 2.5, "boxes": {"clerk": [0.54453, 0.17917, 0.66875, 0.4875], ...}, ...}, ...]
```

Things I learned to do in every layout:

- Give each person a bright color of their own, so the prompt can say who is who.
- Make figures as wide as people in clothes. My first ones were too thin, and the painted people came out bulkier than their boxes.
- Draw walls and floor all the way to the edges of the picture. More on that below.

**Now run your app on the layout,** so on `ref.mp4`. If your rule doesn't fire on the plain figures, find out why first; you've spent nothing yet. My gate counter found 184 of 200 heads on the plain figures and already gave the right answer.

## Step 2: a person sheet for everybody in the clip

A person sheet is a single picture of a made-up person: whole body, close-up, whole body from the other side. It keeps face, hair and clothes the same through the clip and in the next take.

![Three reference sheets of made-up people, each seen from behind, close up from behind, and from the front: a man in a green jacket, a woman in a yellow coat, a man with a teal backpack](images/sheets.jpg)

*Three of the five sheets for the gate clip, AI-generated at $0.01 each. The camera there looks at people's backs, so I asked for the back view first.*

The descriptions go in a text file, a line per person ([`examples/counter-cast.txt`](examples/counter-cast.txt)):

```bash
python3 scripts/repaint.py sheet clerk out/clerk.png examples/counter-cast.txt --log out/spend.tsv --limit 3
```

This prints the full prompt and the price, and sends nothing. Add `--buy` when you mean it, then do the same for `customer`. `--limit` is your budget in dollars, and the script refuses to go over it.

Look at every person sheet before you use it. The clothes have to match your prompt, and the person must not look like anybody you know.

## Step 3: the prompt and the take

The prompt describes the layout, not a film idea. This order has worked for me:

1. A fixed camera, a single take, and "If this text and Video 1 disagree, Video 1 wins". Video 1 is the layout.
2. Who each colored figure becomes, and exactly how many people there are.
3. Every object, where it lies, and what stays empty.
4. The beats, with their times, the same as in the layout.
5. What fills every edge of the picture.
6. The light and the kind of camera. Then what must not appear: text, logos, other people.

![Layout and painted clip side by side: an orange work glove lowers a gear onto its pin in an open gearbox](images/hand.gif)

*Same moment, same camera, $1.00. The layout only had to get the movement and the grip right. Steel, knit and the blue tray are the model's work. AI-generated.*

Flat artwork works as a reference picture too. For the card table I sent a flat drawing of the cards along as an extra image, and every card came out right.

Three prompts to start from: [the gates at the top](examples/gate-prompt.txt), [a gloved hand close up](examples/gloved-hand-prompt.txt), and [the counter example](examples/counter-prompt.txt). I've bought a take with each of them. The glove prompt is from my first try with a grey-blue glove; the orange glove above came later.

This needs the two sheets from step 2, so $0.02 is already spent:

```bash
python3 scripts/repaint.py take out/counter/take1.mp4 examples/counter-prompt.txt out/counter/ref.mp4 5 \
  out/clerk.png out/customer.png --log out/spend.tsv --limit 3
```

```
5 s at 720p, 2 pictures, prompt of 2372 characters: $1.00; $0.02 of $3.00 spent so far
nothing sent; add --buy to pay for it
```

Before you buy, write down three to six things the clip must show, and don't change them afterward. It's very easy to like a clip that doesn't do its job. Then run the same command with `--buy` at the end. HappyWan took 2 to 11 minutes for each of mine. The layout must be 2 to 45 whole seconds long.

If the script stops after printing `task ...`, the job is paid. Don't buy it again, fetch it with the id from that line:

```bash
python3 scripts/repaint.py fetch TASK out/counter/take1.mp4 --log out/spend.tsv
```

On 27 December 2026 I ran the steps on this page from a fresh clone, with `--buy`: the clerk, the customer and the take. It cost $1.02, as the dry runs said. The take came back after 5 minutes and 21 seconds:

![Layout and painted clip side by side. A yellow figure, or a woman in a yellow sweater, carries a parcel to a counter and sets it down in front of a blue figure, or a gray-haired man in a dark blue shirt](images/counter.gif)

*The counter example, first and only take, $1.02 with both person sheets. The people, the shop and the parcel are AI-generated.*

It passed the six marks I had written down before: two people and nobody else, both true to their sheets, the parcel down on time (2.92 s instead of 2.9), a background that moves 0.37 pixels at most, both people found by a detector from 0.5 s on (before that, you see little more than her hand), and nothing readable in the picture. [The marks and the logs](results/counter/marks.md) are in the repo.

It isn't flawless. I showed all 120 frames to another AI model and asked what looks wrong. It suspected synthetic footage: the clerk hardly moves and the room is bare. Both are in my layout, so give your people something to do. It also saw the clerk's face and the wood lose detail toward the end. [By my measurement](results/counter/check.log) the wood doesn't, but his face does get softer, by up to 15%.

## Step 4: check it once, properly

The file comes back with an extra frame, a sound track you didn't ask for, and a color tag that my board's hardware decoder refused. This fixes all three:

```bash
scripts/tidy.sh out/counter/take1.mp4 out/counter/clip.mp4 out/counter
uv run scripts/check_clip.py out/counter out/counter/clip.mp4
```

The check prints how far the still background moves (for the gate clip 0.56 pixels at worst, and I accept up to 3) and writes `clip_sheet.jpg`, a page with a frame every quarter of a second. Read it from the edges inward: extra feet or hands, things that change, the time of your event.

If a mark fails, change the prompt or the layout and buy again under a new name, like `take2.mp4`.

![Six moments of the door clip in a grid, each with its time and thin yellow boxes round the two people](images/check-sheet.jpg)

*Part of the check sheet for a door clip, half a second apart. The thin yellow boxes are the layout's, and the painted people stay close to them. The page also shows a fault: the open door gets darker toward the end. AI-generated.*

**Gotcha:** the layout's boxes aren't automatically true for the painted clip. Let your own detector run on the clip, save its boxes, and compare:

```bash
uv run scripts/check_clip.py out/counter out/counter/clip.mp4 --boxes my-boxes.jsonl
```

`my-boxes.jsonl` has a line per frame, `{"t": 1.25, "boxes": [[x0, y0, x1, y1]]}`, with corners from 0 to 1. It counts a person as found when the area both boxes share is at least half of the area they cover together (IoU 0.5). If that holds in 95% of the frames or more, I use the layout's boxes as truth. If not, mark them on the clip itself. Event times I always read off the clip.

## Step 5: run your app on it

Treat the clip like any other video file. To show both side by side, there's `scripts/side_by_side.sh out/counter/ref.mp4 out/counter/clip.mp4 out/pair.gif`. Here is the doorway I staged for a people counter:

![An office door seen from above and behind. A man walks through and a woman follows right behind him. The label at the door counts them in, and a red card says Two through together](images/doorway.gif)

*The boxes, the counts and the red card are the app's own output from the board. The corridor and the two people are AI-generated. $1.02, first take.*

The app raised its alert at frame 70, [the same frame as on the plain layout](results/door/marks.tsv).

And here is a card table, where the thing to catch is a chip added after betting closed:

![Close view of red chips on green felt. The app counts two chips, a hand passes, then it counts three and shows before and after with a red alert](images/chips.gif)

*Counts, boxes and alert are the app's. The table is AI-generated. The printed picture in the middle of the chips is the model's own idea; my prompt asked for plain ones.*

## Results so far

These are the clips behind my published guides and my own tests, bought from 24 to 27 December 2026, the bad ones too. "Passed" means the clip met every mark I had written down before the run.

**Used in a guide or its video**

| Clip | What I asked for | Passed? | Takes | Cost |
|---|---|---|---|---|
| Ticket gates, 8 s | five people, two of them on a single ticket | **Yes, 6 of 6.** App: 200 of 200 heads, a single alert on the right lane | 1 | $1.65 |
| Office door, 5 s | two people, the second close behind | **Yes, 5 of 5.** App: 2 in, 0 out, a single alert | 1 | $1.02 |
| Gearbox, cover too early, 5 s | a pin stays bare, a gear stays in the tray | **Yes.** App: "missing" in 40 of 40 checks | 1 | $1.00 |
| Gearbox, gear fitted, 5 s | exactly three gears on their pins at the end | **Yes.** App: "done" in 11 of 11 checks after | 1 | $1.00 |
| Parcel on a counter, 5 s: the example on this page | two people, the parcel down at 2.9 s | **Yes, 6 of 6.** No app; a stock detector finds both people in 108 of 108 frames from 0.5 s on | 1 | $1.02 |
| Driver falls asleep, 6 s | both eyes shut from 2.2 s to 4.9 s, close up | **Yes, 6 of 6.** App: a single microsleep alert | 1 | $1.21 |
| Driver looks at a phone, 6 s | head down, eyes on the phone | No. In take 1 he looked past the phone. In take 2 the picture bobs by 5.78 pixels, and my limit was 3. I used take 2 anyway | 2 | $2.41 |
| Gearbox, first try, 5 s | a glove picks up a gear and fits it | Not fully scored. An AI judge said fake; it looks real enough to me | 1 | $1.00 |
| Card table from the side, 6 s | a late chip, countable by its edge | Almost. App: 232 of 232 stacks right; an AI reader out of four miscounted | 1 | $1.20 |
| Card table from above, 6 s | a card dealt on cue, every corner readable | No. All cards right, but an extra hand dips in early. I used the part after it | 1 | $1.20 |

**Tests and misses**

| Clip | What I asked for | What came out | Takes | Cost |
|---|---|---|---|---|
| Casino table, 10 s | four people, chips pushed forward on cue | People and timing right, a stranger's foot at the top edge both times | 2 | $4.00 |
| The same with person sheets, 4 s | the same four people in two takes | Same people, clean edges. Chips hidden in the hand, and 0.3 s late | 2 | $1.64 |
| Forklift, four cameras, 3 s | the same truck and people in all views | The driver changes between views. A still made it into a guide | 1 | $1.20 |
| Forklift again, 6 s, 1080p | the same, with person sheets | Places and times right, but the truck changes between views | 1 | $2.42 |
| First experiments, 5 to 10 s | does this work at all? | It does, but none passed everything. Three of the four were on Muse Video 2 | 4 | $2.50 |

**Together: 21 takes for $24.47.** Ten made it into a guide or its video, so a usable clip has cost me $2.45, misses included. The six rows with a "Yes", all bought since 25 December, passed on the first take.

Not counted: takes for guides that aren't out yet, and earlier tests with other models. The same data is in [`results/clips.csv`](results/clips.csv), with the marks for [the gate](results/gate/marks.tsv) and [the door](results/door/marks.tsv).

"AI judges" and "AI readers" are other AI models. I show them stills without saying what I expect, and the judges also get pictures I know the answer to, so I can tell which to trust ([their answers](results/judges.tsv)).

## Interesting findings

**The model follows places closely, and times fairly well.** In the door clip both people overlapped their layout boxes in 120 of 120 frames. Cameras stood still to within 1.6 pixels, except in the phone clip. Events come a little early or late, never more than 0.33 s in the seven takes of this chart. The counter came later: its parcel was 0.02 s late.

![Dot chart of event times against the layout. Phones on a ticket reader come 0.1 to 0.2 seconds early, a gear and a chip are almost on time, chips come clear of a hand 0.3 seconds late in four takes](images/timing.png)

*The late ones are late by nearly the same amount each time, which is good news: I can let go earlier in the layout. I haven't tested that yet.*

**What the layout leaves open, the model fills in.** My casino layout had plain brown walls that the prompt never mentioned. The model painted carpet there, and a stranger's shoe standing on it, in both takes. Since my prompts name what fills every edge, the foot hasn't come back. The forklift probably has the same cause: my plain truck had no lamps or roof guard, so the model made them up, differently for front and side.

**In the three clips I compared, painted people were easier to detect than plain figures.** A stock detector (YOLOX-S) found the people in the door clip in 235 of 240 cases on the layout and 240 of 240 on the painted clip. At the gates my head detector went from 184 to all 200 of 200. From 0.5 s on, the counter's yellow figure was found in only 54 of 108 frames, the painted woman in all 108. So if your app already works on the layout, that's a good sign.

**Looks aren't worth your time in Blender.** I spent four rounds on a simulated cloth glove, and it never fooled my two AI judges. A $1.00 take over the same movement had better knit, creases and worn metal than any of them, though the judge I showed it to still said fake.

![Enlarged pair: a woman holds her hand to the ticket reader while the man behind her looks at his phone. Left the layout, right the painted clip](images/tap.gif)

*Enlarged from the gate clip. The man's phone is a thin black slab in the layout, and the model even lit its screen. AI-generated.*

**Small things in a hand depend on how you hold them.** A gear about 150 pixels wide, held by its rim at the fingertips, stayed in view. A phone held flat stayed right at gate distance. Casino chips seen from the ceiling were mostly hidden by the fingers in all four takes: in a typical frame, 10% to 41% of the red in the layout was still showing. If the object matters, show it lying still before and after.

**The same input gives another clip.** This model takes no seed on Runway. Without sheets, a second take had different people in the same clothes. With person sheets, all three AI judges I asked saw the same four people in both takes. The table and the walls still changed, so two takes can't be cut together without repair.

## What works, what doesn't

| Shot | Today |
|---|---|
| A fixed camera, up to five people, 3 to 8 s, a single event | **Works** |
| People from behind or at a distance, walking, passing each other | **Works** |
| Cards, print and objects lying still, close up, with the flat artwork as a reference picture | **Works** |
| A gloved hand and a part, close up | **Works.** Three takes, all of them usable |
| Exact timing | **Sometimes.** Within about 0.3 s; read it off the clip |
| Small things in a hand | **Sometimes.** Large in the picture and at the fingertips: yes. Small and far: no |
| Two takes cut together | **Sometimes.** The people hold with person sheets, the room doesn't |
| Longer than 10 s | **Not tried.** The model allows up to 45 s |
| The same truck or person across several cameras | **Not yet.** Places and times are right, looks aren't |
| A face close to the camera | **Works for a single driver.** Eyelids and gaze follow a layout with a more detailed head, which isn't in this repo |

Vehicles and people far away often don't need a video model at all: a Blender render is free, and its truth is exact. Real footage is better still, so I look for that first.

![Two plain layouts. Left, a red figure bends down to put a green bag on the floor beside a bench where a blue figure sits. Right, a yellow figure sets a parcel on a counter](images/examples.jpg)

*Two layouts that come with this repo. To find out if a rule fires at all, this can be enough.*

## What this footage is for

**Good for:** showing how an app works, trying a rule on an event you can't film, finding holes in the app, checking that the whole chain runs before you go out with a camera.

**Not for: measuring accuracy.** The clip shows what I told it to show. If my app gets it right, that says nothing about real people in a real station. "200 of 200 heads" above is a check of that clip. For accuracy you need real footage.

I leave out real people, companies and logos, and I never use a staged clip as proof that something happened.

**Tell your viewers.** I say it in the text next to every clip, and I say what's real first. For example: *"The boxes and the alert are the app's own output. The clip is AI-generated."* On YouTube you have to disclose realistic AI-generated content [when you upload it](https://support.google.com/youtube/answer/14328491) (page undated, read 26 December 2026).

![A yellow forklift from behind in a warehouse aisle. The worker beside it and the driver have white boxes, the forklift has none](images/behind.jpg)

*A hole that a staged clip showed me: my detector finds both people and misses the truck from behind. The boxes are its own, the picture is AI-generated.*

## Prices

Read on 27 December 2026 from [Runway's price page](https://docs.dev.runwayml.com/guides/pricing/), which has no date. A credit is $0.01.

| What | Price | 5 s clip |
|---|---|---|
| HappyWan 480p | 5 credits per second out, plus 5 per second of layout | $0.50 |
| HappyWan 720p, my usual choice | 10 plus 10 | $1.00 |
| HappyWan 1080p | 20 plus 20 | $2.00 |
| Muse Image 2, for a person's sheet | 1 credit per picture | $0.01 |
| Muse Video 2, 720p: cheaper, but people drifted out of their boxes in my first tests | 8 credits per second out, reference video free | $0.40 |

HappyWan came to Runway's API on 7 December 2026 and Muse Image 2 on 16 December ([changelog](https://docs.dev.runwayml.com/changelog/)). I'd plan $2 to $3 for a new shot: a take, and another if it fails.

## Terms

My reading on 26 December 2026, not legal advice.

| Terms | What I took from them |
|---|---|
| [Runway, terms of use](https://runway.com/terms-of-use) (23 October 2026) | It claims no ownership of your outputs and doesn't restrict commercial use. No using them to build a similar or competing product. Runway may train on what you send. An app you give to end users has to show "Powered by Runway" |
| [Runway, usage policy](https://runway.com/safety/usage-policy) (6 March 2026) | No pictures of other people without their permission, no misleading or impersonating people |
| [Runway, commercial use](https://dev.runway.com/learn/commercial-use) (26 October 2026) | YouTube, Meta and TikTok want labels on realistic synthetic media, and the EU has asked for deepfakes to be disclosed since 2 August 2026. Purely AI-generated output gets no copyright in the US |
| [Alibaba Cloud, product terms](https://www.alibabacloud.com/help/en/legal/latest/alibaba-cloud-international-website-product-terms-of-service-v-3-8-0), section 4.48.1 (16 December 2026) | For models bought from Alibaba's own Model Studio, [HappyWan](https://www.alibabacloud.com/help/en/model-studio/happywan-api-reference) among them: no claim on the output, label it where the law asks for it, don't build competing products with it |
| [Meta, terms](https://dev.meta.ai/legal/terms-of-service) (2 December 2026) and [use policy](https://dev.meta.ai/legal/acceptable-use-policy) (16 December 2026) | For the Muse models bought from Meta itself: you own the output, you can't pass it off as made by a human, and you can't train competing models on it |

I couldn't find out whether Alibaba's and Meta's own terms also reach you through Runway. So training a detector on these clips is a gray area. I haven't.

## Work in progress: next

- **The same truck in four cameras.** Draw its guard and lamps into the layout, and give it a sheet like a person.
- **The same room in two takes,** with a clean frame of the first as an extra reference.
- **Letting go earlier.** Move the release 0.3 s forward in the layout.
- **The same people from a second camera,** and clips longer than 10 seconds.
- **Other models.** [LTX-2.5 Layout to Render](https://docs.ltx.io/open-source-model/vfx-post-production/layout-to-render) is built for this and has [open weights](https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render) behind a sign-in, under its own license. I haven't tried it (pages undated, read 26 December 2026).

New results go into the tables above.

## What's in here

| File | What it does |
|---|---|
| `scripts/layout.sh`, `layout.py`, `layout_pack.py` | draw a scene in Blender, write the reference clip, the truth and a page of frames to look at |
| `scripts/repaint.py` | make person sheets and takes on Runway, with a price check and a budget limit. `--selftest` proves the limits without a network |
| `scripts/tidy.sh` | cut the extra frame and the sound, fix the color tag |
| `scripts/check_clip.py` | background shift, a page of frames to read, and your detector's boxes against the layout's |
| `scripts/side_by_side.sh` | layout and take next to each other, as a GIF |
| `examples/` | the counter, a waiting hall with a bag put down, and the ticket gates, with prompts |
| `verify` | checks, for free, that the scripts start, the budget limits hold and the gate's numbers come out as on this page |
| `results/clips.csv`, `takes.csv` | the results tables, and every take with its price and the time it took |
| `results/readings.csv` | event times and background shifts, clip by clip |
| `results/judges.tsv` | what the AI judges answered |
| `results/counter/`, `gate/`, `door/` | the marks and logs of these three takes, with the scripts that measured them |
| `results/claims.tsv` | where the numbers on this page come from |

All of it is tested, `--buy` with a single purchase: two sheets and a take on 27 December 2026. I've changed how `repaint.py` sends and collects a job since then, and tested that and `fetch` only against a stand-in for Runway. So start with a sheet for $0.01.

## Credits and license

- **Video:** HappyWan by Alibaba, through [Runway](https://docs.dev.runwayml.com/).
- **Pictures of people:** Muse Image 2 by Meta, through Runway. Nobody in them is real.
- **The apps in the clips,** each with its own guide: [ticket gates](https://github.com/SamuelAlexander/dragonwing-fare-gate), [doorway](https://github.com/SamuelAlexander/dragonwing-people-analytics), [gearbox](https://github.com/SamuelAlexander/dragonwing-tap-the-gap), [card table](https://github.com/SamuelAlexander/dragonwing-table-twin), [forklift](https://github.com/SamuelAlexander/dragonwing-near-miss-twin), [driver](https://github.com/SamuelAlexander/dragonwing-driver-monitoring).

The code is under [Apache-2.0](LICENSE). So are the pictures, as far as I hold rights in them. If you reuse a picture, please keep the note that it is AI-generated.
