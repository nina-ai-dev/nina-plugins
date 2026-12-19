# nina-plugins: Nina's plugin marketplace

The official marketplace of Nina's plugins, organized the way Claude Code's marketplaces are. The listing is
[`.nina-plugin/marketplace.json`](.nina-plugin/marketplace.json). It names each plugin and says where it comes
from. Each source is pinned to a commit, the version its owner certified (nina-live
[`docs/design/plugins.md`](https://github.com/nina-ai-dev/nina-live/blob/main/docs/design/plugins.md)).

| Plugin | Kind | What she gains | Source |
|---|---|---|---|
| `home-assistant` | full | the home: lights, ventilation, TV, scenes, a room's comfort | [nina-ha-plugin](https://github.com/nina-ai-dev/nina-ha-plugin) |
| `google-services` | full | her agenda on the person's calendar and tasks, photos, YouTube | [nina-google-plugin](https://github.com/nina-ai-dev/nina-google-plugin) |
| `nina-android` | endpoints | the tablet's and phone's tools, media player, alarms | built into [nina-pocket](https://github.com/ibnHatab/nina-pocket) |

## Categories

Her settings list the plugins as a tree. Two things make it:

- **The categories there are** are this marketplace's: `categories` in `marketplace.json`, the branches in their order,
  each with its title, its line and its groups. A new branch or group is added there, and nowhere in Nina.
- **A plugin's tag** is its own: `category` in its `plugin.yaml`, `branch` or `branch/group`. Nina reads it from the
  plugin she loaded. The copy in a plugin's entry here only places one not installed yet; `check.py` refuses a copy
  that differs from the plugin's, or a category that is not listed.
- **The devices a plugin is deployed on** are its own too: `targets` in its `plugin.yaml`, of `host` (a computer of
  her own, a Pi or a PC), `android` (her app on a phone or a tablet) and `ios` (her app on an iPhone or iPad, when she
  runs there); every entry here carries a copy. Her store offers only the plugins for the device she runs on, and
  refuses to install another's (by its entry, then by its plugin.yaml). Today `host` is for a computer only, and
  `nina-android` for Android only; the rest are for both. `check.py` refuses an entry without targets, an unknown
  one, or one that differs from its plugin.yaml's (a pinned release from before the tag is noted until its next).

| Branch | What is there | Today |
|---|---|---|
| `persons` | who stands in for her | `persona-elio`, `persona-juliette`, `persona-silas`, `persona-solenne`, `persona-teodor` |
| `skills` | what she knows to do, by the place | `travel` (no place of its own); `skills/home`: `household`, `kitchen`; `skills/office`: `office-worker` |
| `services` | what she reaches outside | `services/google`: `google-services`; `services/messaging`: `communication`; `services/information`: `search`, `feeds` |
| `management` | what she runs | `management/devices`: `home-assistant`, `tuya`, `prana`; `management/machines`: `host`, `nina-android` |

Another marketplace may list `categories` of its own: new branches come after the official ones. A plugin with no tag, or
one whose branch no marketplace lists, is under Other.

## Installing

On a Nina machine, with nina-live's `nina-plugin` (it knows this marketplace already):

```sh
nina-plugin list -a                            # what is installed, and what the marketplaces offer
nina-plugin install google-services            # or google-services@nina-plugins
nina-plugin marketplace add someone/their-plugins   # a side developer's marketplace: your choice to trust it
nina-plugin install weather@their-plugins
nina-plugin update                             # fetch the marketplaces again, reinstall at their listed commits
nina-plugin uninstall weather
```

An installed plugin loads at her next start, beside the deployment's own plugins (`nina.yaml plugins:`). If both
name the same plugin, the deployment's entry wins. Today an installed plugin brings its manifest and its cards
(`web/`, shown on her screens). Its domains join her composition, and its bindings load, once nina-live's
plugin registry is in place: a plugin's knowledge reaches her rules only when it is certified.

## Your own marketplace

A marketplace is any git repository with a `.nina-plugin/marketplace.json`:

```json
{"name": "their-plugins", "owner": {"name": "A developer", "url": "https://example.org"},
 "plugins": [
   {"name": "weather", "kind": "endpoints", "category": "services/information", "targets": ["host", "android"], "version": "0.2.0", "description": "the forecast",
    "source": {"source": "github", "repo": "someone/nina-weather", "ref": "main", "sha": "<40-hex commit>"}},
   {"name": "chess", "kind": "knowledge", "source": "./plugins/chess"},
   {"name": "pager", "source": {"source": "git", "url": "https://git.example.org/pager.git", "ref": "v1"}}]}
```

- **Names:** a plugin's `name` is its `plugin.yaml` name, the key of Nina's registry. Use lowercase letters,
  digits and `-`, each name once.
- **Sources:**
  - `"./path"`: inside the marketplace's own repository;
  - `{"source": "github", "repo"}` or `{"source": "git", "url"}`, each with an optional `ref`, and a `sha` to pin
    a certified commit;
  - `{"source": "builtin", "app"}`: the plugin ships inside an app.
- **Its own rules:** a plugin whose `plugin.yaml` brings a rule package (`module: package: {name, dir, image}`) is
  listed with `package_sha256`, the digest of that package as certified. Nina loads its rules beside hers only when
  their digest is this pin (the plugin's own word is never taken). `check.py --fetch` computes it at the pinned commit.
- **A plugin** is a repository with a `plugin.yaml` at its root. See
  [nina-ha-plugin's](https://github.com/nina-ai-dev/nina-ha-plugin/blob/main/plugin.yaml) for the parts it can
  name: domains, interface, world, binding, setup, cards (`web: web/cards.json`).
- **Checking it:** `python3 scripts/check.py PATH --fetch` checks a listing, fetches each source and compares its
  `plugin.yaml` name. This repository's CI runs it on every push.

A plugin's cards run on her screens. Add only the marketplaces you trust.
