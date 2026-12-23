# Research explainer videos

One short vertical video (1080×1920, 30 fps, with a narrator) per published paper of the Evanseck group,
for the lab Instagram and the Research tab of the website. One new video is made each month.

## House rules (every video)
- **Every statement is a direct quote from the paper**, in quotation marks, with a gold bar and the
  short citation under it. Only scene titles and labels are our own words. Quote the open-access
  full text (PubMed Central) or the abstract; never paraphrase a finding as if quoted.
- **The narrator tells the paper's story** in plain, short sentences: what the question is, what was done, what was
  found, why it matters. He says only what the paper says, with its caution kept ("may", "suggests") and its numbers
  exact. The quotations stay on screen as the evidence; the narrator does not read them out. Pictures appear when he
  reaches them. Each video comes with a table for Dr. Evanseck: every spoken line and where the paper says it.
- **Real structures wherever they exist**: PDB entries for biomolecules (RCSB), published Cartesian
  coordinates (Supporting Information) for computed molecules. Anything else is labelled on screen:
  "drawing" or "3D model built from the chemical structure, not a computed geometry from the paper".
- **Look**: white page, CMU Serif (fonts/cmu-serif), gold rule and kicker at the top, ink headline,
  "Evanseck Research Group · Duquesne University" footer. Colours: gold = the highlight
  (palindromes, favoured path); RNA kissing complexes blue, extended duplexes green, single hairpins grey.
- **Biomolecules** (rna/mol.py): smooth tubes through the P atoms, base pairs found from the coordinates
  and drawn as one rung from strand to strand; unpaired bases as short sticks; slow spin, upright.
- **Small molecules** (organic/ballstick.py): glossy ball-and-stick (C grey, H white, N blue, O orange,
  Li purple), slow spin.
- Last scene: the paper's own concluding sentence, the full citation with DOI, and credits for every
  structure source.
- Check every number, label, residue range and palindrome against the paper before rendering.

## The voice (narrate.py)
0. Once per session: `python3 tools/video/narrate.py get-voice /tmp/voice` (a folder outside the repository).
1. Write `story.json` in the video's folder: one list of sentences per scene.
2. `python3 tools/video/narrate.py speak tools/video/<folder> --voice <folder with the voice files>`. It prints how each
   sentence is pronounced: read that and respell what is wrong ("s two m", "SARS Co V", or `[[phonemes]]`).
3. The script takes its timing from `cues.json` (`T = narrate.Timing(HERE)`, `T.at(scene, sentence)`, `T.end`, `T.credits`),
   and adds the sound after drawing. The last scene shows `narrate.CREDIT`.
The voice is Piper's en_US-ryan-high, from Piper's GitHub release. It is for non-commercial use with credit:
show `narrate.CREDIT`, and never put the voice files in this repository.

## Setup in a fresh session
```
pip install --break-system-packages cairocffi rdkit fonttools brotli piper-tts
mkdir -p ~/.fonts && for f in cmu-serif-500-roman cmu-serif-500-italic cmu-serif-700-roman; do
  python3 -c "from fontTools.ttLib import TTFont;t=TTFont('fonts/cmu-serif/$f.woff2');t.flavor=None;t.save('$HOME/.fonts/$f.ttf')"; done
fc-cache -f
```
Render: `python3 tools/video/rna/rna2.py` or `python3 tools/video/organic/org.py`
(`still N T` draws one frame of scene N at time T). A new video gets its own folder and script,
copied from the nearest existing one.

## Which papers
- The group's own published journal papers (data/publications.json), newest without a video first.
- For **organic** videos, also papers a **current student** co-authored with another group
  (data/member_work.json, "Collaborations by current members"). Say on screen that it is a
  collaboration, and credit the other group's authors in full in the last scene.
- Never unpublished work.

## Where a finished video goes on the website
Each broad topic of the Research tab (content/research/1-rna, 2-organic) has one player that plays
all of its videos (journal covers have their own row below). Put the video in images/research/videos/
(name.mp4, plus name.jpg: a still frame for before it plays) and add it to the subtopic it belongs to:
```
videos:
  - file: images/research/videos/name.mp4
    doi: 10.xxxx/xxxxx
    title: "Short title"
```

## Instagram
Never post from a session. A person posts, by merging the pull request (if `post_on_merge` is on in scripts/config.json)
or with the "Post a video to Instagram" button. For each new video:
- in its data/research_videos.json entry, add `"caption"` and `"instagram": "post"`. The caption is a one-line hook, two
  short sentences that say only what the paper says, the title, the journal and year, `doi.org/<DOI>` and at most three hashtags;
- keep it the last entry in the list: the button's "The newest video" is the last one;
- show the full caption in the pull request, with: "Merging may post this video to Instagram. Merge only after
  Dr. Evanseck has approved the video and the caption."

## Done so far: see data/research_videos.json
