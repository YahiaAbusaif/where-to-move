# Privacy and memory

What a person tells you is theirs. It is kept for them in one folder on their computer and used only for their plan.

## One folder per person

- `relocation-plan/<person>/` holds everything about one person. `person relocation-plan <name>` makes it, with an empty `facts.md` and a `.gitignore` that keeps the whole `relocation-plan/` out of git.
- Use `me` for the person you talk to. For somebody else ("now for my sister") use a first name or nickname they pick.
- People who move together share one folder: a couple or a family is one plan, and `facts.md` says who each fact is about.
- Work in one folder at a time. Never open another person's folder, copy from it, or tell one person what another one said. When it is not clear who a fact is about, ask.
- They tell you something about a person who gets their own plan ("my brother wants one too, he hates cold"): make that person's folder now, save the fact there with who said it, and say so.
- A folder with the same name exists already: ask whether it is the same person before you read it.

## Saving what they say

- Write each fact about them into `facts.md` as soon as they say it, before your next question: `- 2026-12-26: Rents for 900 a month, contract ends in August.` Also small ones that have no key in `answers.json` (a parent to care for, a bad memory of a city, a friend in Lisbon).
- `answers.json` holds what the script reads. `facts.md` holds the rest and their own words. Read both when you resume, and do not ask again for what they hold.
- When a fact changes, replace the line and give it today's date. Then change `answers.json` too.
- Health, religion, sexuality, politics or a criminal record: only what they offer and only when it changes which country fits, in as few words as that needs.
- Never write down ID numbers, passport numbers, passwords, bank account numbers or full birth dates, also when they send them. Say that you left them out.
- Do not put any of this in the assistant's own memory or in a shared notes file. Those mix people and projects.

## Nothing leaves the folder

- A web search or a page address holds only the rule you look up: passport, permit type, country. "Portugal D8 income requirement Brazilian citizen" is fine. A search for rents names the city and the kind of flat. A search for a degree holds the degree, the field, the passport and the country, never grades, test scores, money or the university they are at now. Never a name, employer, home address, exact income or savings, health or family story. Compare the numbers yourself, on their computer.
- Never fill in an online form, calculator or chat with their data.
- Another agent or model that helps you gets the same general question as a web search. Compare its answer with their numbers yourself.
- Never commit, push, upload, publish or post anything from `relocation-plan/`, and never put it in an issue, a pull request, a test or the skill's own folder. One exception: `contribution.json`, made by `contribute` from public facts only, after they saw its content and said yes to it. The steps are in `contributing.md`.
- Share only when they ask for it, and then only what they name. Say what will be in it and who can see it, and wait for their yes.

## What to tell them

Once, right after the folder is made, in their language: "What you tell me is saved in <folder> on this computer, not encrypted, and I put it nowhere else. A cloud drive that syncs this folder copies it, and the chat goes to the company behind this assistant. Ask me to show, change or delete it at any time." When the folder is inside a synced drive (OneDrive, Dropbox, iCloud), say so and offer another folder.

When they ask how private it is, be exact:

- The files are not encrypted. Anyone who can open the folder on this computer can read them, and a folder synced to a cloud drive is copied there.
- The chat itself goes to the company behind the assistant, under that company's terms.

## Forget

- "Forget that": delete the line in `facts.md` and the value in `answers.json`, and run the script again so its files change too. Look for it in `STATUS.md`, `what-if/`, `route-screen.md`, `deep-dives/` and `recommendation.md`.
- "Delete everything about me": name the folder, say it cannot be undone, and delete only that folder after their yes.
