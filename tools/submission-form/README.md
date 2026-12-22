# The submission form

The form on **Submit a Record** sends to a small script in the Archive's own Google account. Each submission arrives as:

- a private folder in Drive, under **Pleroma Archive submissions**, with files ready to drop into `texts/submitted/`
- a row in the **Submissions** sheet in the same place, recording what was agreed and when
- an email to the Archive. Replying to it answers the writer

## Setting it up, once

Use a computer, signed in to Google as the Archive (pleromaarchive@gmail.com) and no other account.

1. Go to <https://script.google.com> and choose **New project**. Name it `Archive submissions`.
2. Delete what's in the box, paste in all of [Code.gs](Code.gs), and press the save icon.
3. Choose **setup** in the list beside **Debug**, then **Run**. Google asks for permission. It warns that the app isn't
   verified, because it's your own: choose **Advanced**, then **Go to Archive submissions**, then allow it.
4. Choose **Deploy → New deployment**. Click the cog and pick **Web app**. Set **Execute as** to **Me** and
   **Who has access** to **Anyone**. Press **Deploy** and copy the web app address, which ends in `/exec`.
5. Put that address in `FORM_URL`, near the top of `tools/build.py`. Until it's there, the page shows only the email route.

## Changing the script later

Paste the new version in, then **Deploy → Manage deployments → pencil → Version: New version → Deploy**. That keeps the
same address. A "New deployment" makes a different one.

## When someone asks for their work to be removed

Delete the text from `texts/submitted/`, then its folder in Drive, and clear their row in the sheet.

Submissions that aren't published should go from Drive and the sheet within 6 months, as the privacy page promises.
