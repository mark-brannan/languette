# Changelog

## [0.0.39](https://github.com/mark-brannan/languette/compare/v0.0.38...v0.0.39) (2027-01-01)


### Features

* **guard-databases:** deny SQL that erases stored data until the user approves the run ([#523](https://github.com/mark-brannan/languette/issues/523)) ([035ff84](https://github.com/mark-brannan/languette/commit/035ff84d637685aa452abe8424d48d58ef1a2528))
* **guard-review-threads:** a setting names the command that resolves a thread ([#537](https://github.com/mark-brannan/languette/issues/537)) ([5b4c65d](https://github.com/mark-brannan/languette/commit/5b4c65db2c6faa1c6d3e2037ec1350ec5db4f52d))

## [0.0.38](https://github.com/mark-brannan/languette/compare/v0.0.37...v0.0.38) (2026-12-30)


### Features

* **guard-worktrees:** a worktree the brief names is the subagent's own; other reaches warn ([#515](https://github.com/mark-brannan/languette/issues/515)) ([813fb5c](https://github.com/mark-brannan/languette/commit/813fb5cbd1d22af01f0f77233f6443c7597ccd9a))
* **install:** a Nix flake that brings python3, shfmt and gh ([#521](https://github.com/mark-brannan/languette/issues/521)) ([ac4e26f](https://github.com/mark-brannan/languette/commit/ac4e26f28c99e56177f106ebb0591cb0a4581382))
* **publish:** ship languette.pyz on each release ([#514](https://github.com/mark-brannan/languette/issues/514)) ([60fe0e8](https://github.com/mark-brannan/languette/commit/60fe0e88c13c7b3574c70f01ae2d1c47c9b674f4))
* **uninstall:** list what is left behind, and fill small install gaps ([#524](https://github.com/mark-brannan/languette/issues/524)) ([b798bfe](https://github.com/mark-brannan/languette/commit/b798bfef8938a2b33dff979fb29b19a7d54e055f))


### Bug Fixes

* **guard-private-terms:** a deny names the list and the line, never the term ([#525](https://github.com/mark-brannan/languette/issues/525)) ([c6fb467](https://github.com/mark-brannan/languette/commit/c6fb4671b5cb7bf898d944c7f3fdd5b826726a1f))
* **guard-recursive-delete:** quoted text of a non-shell command is data ([#469](https://github.com/mark-brannan/languette/issues/469)) ([8b85d2b](https://github.com/mark-brannan/languette/commit/8b85d2b7462f1c4cd512f3dd66e990b0c6ae5293))
* **guards:** a Linear or Jira issue is not judged as GitHub's ([#511](https://github.com/mark-brannan/languette/issues/511)) ([5a67498](https://github.com/mark-brannan/languette/commit/5a67498124dc40e7ed57530e632fabc655b307f4))
* **guards:** a quoted search or test name behind a wrapper is text ([#516](https://github.com/mark-brannan/languette/issues/516)) ([00fbfb3](https://github.com/mark-brannan/languette/commit/00fbfb3af162e5697e8f6b9922749681f2fff106))
* **hooks:** a stalled hook is let through after 60 s, not ten minutes ([#522](https://github.com/mark-brannan/languette/issues/522)) ([6974478](https://github.com/mark-brannan/languette/commit/69744788b3f86f09c67de50d27c3a9e30fbf48f7))
* **messages:** a stash-pop deny and a subagent's deny name a way that works ([#519](https://github.com/mark-brannan/languette/issues/519)) ([84ab0c7](https://github.com/mark-brannan/languette/commit/84ab0c76cd33992480208b8366adb776546c1d1b))
* **messages:** every deny names languette's version ([#513](https://github.com/mark-brannan/languette/issues/513)) ([70fc305](https://github.com/mark-brannan/languette/commit/70fc305cca1012094da139ff96008bed3f00cf6a))
* **require-well-formed:** a backup reads the command when the syntax check crashes ([#509](https://github.com/mark-brannan/languette/issues/509)) ([c975f29](https://github.com/mark-brannan/languette/commit/c975f2945694e76eeccb5195750e0ee0befb3037))
* **run:** a crashed guard passes the call with a note, the syntax check aside ([#507](https://github.com/mark-brannan/languette/issues/507)) ([8288b85](https://github.com/mark-brannan/languette/commit/8288b851b78233d895f71e89af7ace6f1648cd67))


### Performance

* **hooks:** no python start-up on a call no enabled guard reads ([#512](https://github.com/mark-brannan/languette/issues/512)) ([32f2b51](https://github.com/mark-brannan/languette/commit/32f2b5164fccc89ec9c38a3def1adbb92f3fff01))

## [0.0.37](https://github.com/mark-brannan/languette/compare/v0.0.36...v0.0.37) (2026-12-27)


### Bug Fixes

* **doctor:** check the allow lists set in the environment ([#503](https://github.com/mark-brannan/languette/issues/503)) ([a5e7846](https://github.com/mark-brannan/languette/commit/a5e78465673c61fbe24cdaf06cd716ffcd76200a))
* **doctor:** the doctor's own probes stay out of the decision record ([#501](https://github.com/mark-brannan/languette/issues/501)) ([876f558](https://github.com/mark-brannan/languette/commit/876f558ff6fed1933408e0f9012715e7d5303284))
* **guard-git-stacked-base:** look up open PRs without GNU timeout ([#491](https://github.com/mark-brannan/languette/issues/491)) ([ffaec05](https://github.com/mark-brannan/languette/commit/ffaec05b88668ea43f269be8e6fb34115717e63e)), refs [#479](https://github.com/mark-brannan/languette/issues/479)
* **guard-git-work-loss:** staging passes in a repository the same command just made ([#504](https://github.com/mark-brannan/languette/issues/504)) ([81e3264](https://github.com/mark-brannan/languette/commit/81e3264a4fa98ed2c8bc261161dbb65ad7fef084))
* **guards:** five guards pass what they cannot tell ([#498](https://github.com/mark-brannan/languette/issues/498)) ([db0f08a](https://github.com/mark-brannan/languette/commit/db0f08a6feb72f59082214de7421c45b575f9b32))
* **require-well-formed:** deny whatever the parser refuses again ([#505](https://github.com/mark-brannan/languette/issues/505)) ([5c12ea3](https://github.com/mark-brannan/languette/commit/5c12ea3aca8ce094507c46b6a9fcd5245e755013))


### Documentation

* **design:** who the guards are for: Homer, not Burns or Flanders ([#506](https://github.com/mark-brannan/languette/issues/506)) ([5db5eff](https://github.com/mark-brannan/languette/commit/5db5eff89b4c588d9a9c835f00f9ec8940d8f9eb))

## [0.0.36](https://github.com/mark-brannan/languette/compare/v0.0.35...v0.0.36) (2026-12-26)


### Features

* **guard-cross-session-send:** opt-in, off by default ([#499](https://github.com/mark-brannan/languette/issues/499)) ([e338e4e](https://github.com/mark-brannan/languette/commit/e338e4e81e88c23dbc7a6c4ce8f3515015289959))


### Bug Fixes

* **ask-first:** an approval binds to the command its ask showed ([#455](https://github.com/mark-brannan/languette/issues/455)) ([f0773bb](https://github.com/mark-brannan/languette/commit/f0773bbb0bc54e184f59fa05a8d875fd08eda9ae))
* **guards:** a command a guard cannot read passes ([#500](https://github.com/mark-brannan/languette/issues/500)) ([18a2046](https://github.com/mark-brannan/languette/commit/18a2046a182ee6c103e17b91bfedad38ac75ce0c))
* **guards:** three guards pass what they can't tell instead of asking ([#497](https://github.com/mark-brannan/languette/issues/497)) ([554eb2b](https://github.com/mark-brannan/languette/commit/554eb2b6a55897927f70ac94e2d5274349da3e60))
* **messages:** every deny names its guard and the setting that lifts it ([#490](https://github.com/mark-brannan/languette/issues/490)) ([b673691](https://github.com/mark-brannan/languette/commit/b673691615f6e9d950666467a438f2a5efd74d47))


### Documentation

* move project instructions to AGENTS.md ([#493](https://github.com/mark-brannan/languette/issues/493)) ([e7e4921](https://github.com/mark-brannan/languette/commit/e7e492140760c4ce4f9dd717debd28adc64f8df1))
* not sure means pass, at the top of the agent instructions ([#494](https://github.com/mark-brannan/languette/issues/494)) ([5a73977](https://github.com/mark-brannan/languette/commit/5a7397711445951f37356f2bc933ee056b41da52))

## [0.0.35](https://github.com/mark-brannan/languette/compare/v0.0.34...v0.0.35) (2026-12-25)


### Features

* **doctor:** say when the command and the plugin differ in version ([#489](https://github.com/mark-brannan/languette/issues/489)) ([dbcf3e1](https://github.com/mark-brannan/languette/commit/dbcf3e134cbef946049d673a158d4bc012a383aa)), refs [#475](https://github.com/mark-brannan/languette/issues/475)
* **world:** one deadline for all of a run's program-backed facts ([#470](https://github.com/mark-brannan/languette/issues/470)) ([1858cc3](https://github.com/mark-brannan/languette/commit/1858cc3efd8be2d71edf1dd090e355f569c8cd36))


### Bug Fixes

* **guard-private-terms:** screen the inline-comment MCP tool ([#464](https://github.com/mark-brannan/languette/issues/464)) ([95cc02f](https://github.com/mark-brannan/languette/commit/95cc02f8dcb9f48f67ce63541834d2b620111e16)), refs [#460](https://github.com/mark-brannan/languette/issues/460)
* **guard-worktrees:** the foreign deny names which self-made worktrees are own ([#467](https://github.com/mark-brannan/languette/issues/467)) ([674d175](https://github.com/mark-brannan/languette/commit/674d1753cfaffcb35cfb2be8656f8d5a2a729a5e))
* **run:** deny a command the parser refuses under --guard ([#462](https://github.com/mark-brannan/languette/issues/462)) ([dc48c80](https://github.com/mark-brannan/languette/commit/dc48c80df55f4e2dc89b15b523300870b3334af6)), refs [#375](https://github.com/mark-brannan/languette/issues/375)

## [0.0.34](https://github.com/mark-brannan/languette/compare/v0.0.33...v0.0.34) (2026-12-21)


### Bug Fixes

* **guard-disks:** a cd no longer refuses an ordinary file write ([#461](https://github.com/mark-brannan/languette/issues/461)) ([cca4892](https://github.com/mark-brannan/languette/commit/cca4892239119334d7c73c85db2499e743b8bf64))
* **guard-git-stacked-base:** look up a deletion where a cd moved it ([#463](https://github.com/mark-brannan/languette/issues/463)) ([07d336e](https://github.com/mark-brannan/languette/commit/07d336ef1e8bc366c1541e2c8bb72b5c6316df6b))
* **guard-pipe-to-shell:** a download whose URL is a substitution is denied ([#474](https://github.com/mark-brannan/languette/issues/474)) ([d4e4e37](https://github.com/mark-brannan/languette/commit/d4e4e37cd8672025f783e3b2f232af4ae518b002))
* **guard-review-threads:** a signature's session hex is not a commit ([#466](https://github.com/mark-brannan/languette/issues/466)) ([f44d322](https://github.com/mark-brannan/languette/commit/f44d32223e0549c1f8a53f36a0509700046e6aad))
* **scan:** a &lt;&lt; inside arithmetic opens no heredoc ([#454](https://github.com/mark-brannan/languette/issues/454)) ([21afe73](https://github.com/mark-brannan/languette/commit/21afe73bdf96e3665a713fda6938b76dbaaad5d3))


### Documentation

* **contributing:** approved guards go ahead with no ready wait ([#457](https://github.com/mark-brannan/languette/issues/457)) ([f06276b](https://github.com/mark-brannan/languette/commit/f06276b06ee310d166b2ec4e5bb8473794867165))
* **decisions:** Python 3.9 and its tests stay ([#485](https://github.com/mark-brannan/languette/issues/485)) ([0c0aa5a](https://github.com/mark-brannan/languette/commit/0c0aa5a2e8b665146ce1e5910261c845d672b43c))
* **research:** the number each guard's default turns on ([#426](https://github.com/mark-brannan/languette/issues/426)) ([#465](https://github.com/mark-brannan/languette/issues/465)) ([212d49f](https://github.com/mark-brannan/languette/commit/212d49f33857855616dda386e36732a955e174cf))


### Dependencies

* bump pytest-xdist from 3.8.0 to 3.9.0 in the dev-dependencies group ([#483](https://github.com/mark-brannan/languette/issues/483)) ([5d953b5](https://github.com/mark-brannan/languette/commit/5d953b597d12898fccd0424d2e84dd907617b12f))

## [0.0.33](https://github.com/mark-brannan/languette/compare/v0.0.32...v0.0.33) (2026-12-11)


### Features

* tell Forgejo and Gitea remotes by host, ask them through tea ([#441](https://github.com/mark-brannan/languette/issues/441)) ([e7de963](https://github.com/mark-brannan/languette/commit/e7de963e4e245209e037dd5de7d7124a212a4386))


### Bug Fixes

* **scan:** read a here-string a shell takes; guard-infra sees eksctl delete ([#443](https://github.com/mark-brannan/languette/issues/443)) ([cd855e7](https://github.com/mark-brannan/languette/commit/cd855e7badf5580794bac0adc3d5c2b405a98534))


### Documentation

* **research:** split the replay's firings into real and harness ([#442](https://github.com/mark-brannan/languette/issues/442)) ([7f3cc14](https://github.com/mark-brannan/languette/commit/7f3cc1458604fae538ad0de07645db9402110062))


### Dependencies

* keep pytest 8 on the 3.9 floor's pins ([#450](https://github.com/mark-brannan/languette/issues/450)) ([45e3277](https://github.com/mark-brannan/languette/commit/45e3277a18aefda37218f0685a596dd4f6899744))

## [0.0.32](https://github.com/mark-brannan/languette/compare/v0.0.31...v0.0.32) (2026-12-07)


### Features

* **public:** import languette's public parts from Python ([#447](https://github.com/mark-brannan/languette/issues/447)) ([14c34d9](https://github.com/mark-brannan/languette/commit/14c34d93f19558f6b683ab48d30524e9fe65c621))

## [0.0.31](https://github.com/mark-brannan/languette/compare/v0.0.30...v0.0.31) (2026-11-28)


### ⚠ BREAKING CHANGES

* a session with no transcript keeps the issue door shut and owns no linked worktree. guard-git-work-loss relaxes in a linked worktree only when the transcript vouches for it. A repeat push to a default branch asks GitHub every time.

### Features

* guards read the transcript, never state they wrote ([#444](https://github.com/mark-brannan/languette/issues/444)) ([0f76ee1](https://github.com/mark-brannan/languette/commit/0f76ee1090c98d1df3a536bb3b03b41885612d74))

## [0.0.30](https://github.com/mark-brannan/languette/compare/v0.0.29...v0.0.30) (2026-11-18)


### Bug Fixes

* run on python3 3.9, the one macOS ships, instead of denying every call ([#437](https://github.com/mark-brannan/languette/issues/437)) ([ac6789b](https://github.com/mark-brannan/languette/commit/ac6789b846a6e83511a59c03f81e016a24ec510c))


### Documentation

* **research:** what a user says about asks, against the verdict design ([#436](https://github.com/mark-brannan/languette/issues/436)) ([d8d47b6](https://github.com/mark-brannan/languette/commit/d8d47b662d9cb240d88715ef763381f90f5d973f))

## [0.0.29](https://github.com/mark-brannan/languette/compare/v0.0.28...v0.0.29) (2026-11-17)


### ⚠ BREAKING CHANGES

* remove prose-budget-commit and hold the portability line over what ships ([#428](https://github.com/mark-brannan/languette/issues/428))

### Features

* remove prose-budget-commit and hold the portability line over what ships ([#428](https://github.com/mark-brannan/languette/issues/428)) ([18f8de6](https://github.com/mark-brannan/languette/commit/18f8de6ce2e85bf3aec55248e40ac73e7257b0c4))

## [0.0.28](https://github.com/mark-brannan/languette/compare/v0.0.27...v0.0.28) (2026-11-17)


### Bug Fixes

* **reads:** cap the uncapped reads, hold an unclosed heredoc's text once ([#430](https://github.com/mark-brannan/languette/issues/430)) ([9167eb1](https://github.com/mark-brannan/languette/commit/9167eb10c770326f646a5e74fc50d765721211ea))


### Documentation

* **approvals:** a yes keeps no clock, and why that costs the user less ([#425](https://github.com/mark-brannan/languette/issues/425)) ([21158ff](https://github.com/mark-brannan/languette/commit/21158ff57369438da4c78d45348a4f97f41e91ed))
* **decisions:** languette does not detect a headless run ([#427](https://github.com/mark-brannan/languette/issues/427)) ([f040cb0](https://github.com/mark-brannan/languette/commit/f040cb004580f649d6dcc1d62daacb4a844666fa))
* **forges:** glab mr note verbs verified; why two guards have no GitLab row ([#429](https://github.com/mark-brannan/languette/issues/429)) ([dcca87b](https://github.com/mark-brannan/languette/commit/dcca87b0be8d5cf00d2cae76496a3b676eb029c3))
* **research:** every guard on, replayed over recorded agent commands (sampled) ([#431](https://github.com/mark-brannan/languette/issues/431)) ([91396c8](https://github.com/mark-brannan/languette/commit/91396c882f02ec1b6e428620416735abb2abc5ad))

## [0.0.27](https://github.com/mark-brannan/languette/compare/v0.0.26...v0.0.27) (2026-11-17)


### Features

* **guards:** in dontAsk, the approval guards leave the call to the user ([#421](https://github.com/mark-brannan/languette/issues/421)) ([35e315e](https://github.com/mark-brannan/languette/commit/35e315e62d2ae9e896f5d711a7d08355d6b2d7ab))
* **verdict:** an asks option that denies a guard's ask, with how to restate the call ([#422](https://github.com/mark-brannan/languette/issues/422)) ([3d6339b](https://github.com/mark-brannan/languette/commit/3d6339b7cdfd714250c8bd9e6028aefe057aacdb))


### Documentation

* **research:** the rows of [#375](https://github.com/mark-brannan/languette/issues/375) that are still open ([#420](https://github.com/mark-brannan/languette/issues/420)) ([8a6f5c4](https://github.com/mark-brannan/languette/commit/8a6f5c4e66c63b61cef5bf679a115908dad2cc3c))

## [0.0.26](https://github.com/mark-brannan/languette/compare/v0.0.25...v0.0.26) (2026-11-12)


### Features

* **doctor:** report the sandbox and Read deny rules beside the guards ([#416](https://github.com/mark-brannan/languette/issues/416)) ([709148d](https://github.com/mark-brannan/languette/commit/709148d81a4f360e82effeebbf54382856cf8732))


### Bug Fixes

* **posts:** one reader of where a post's body comes from ([#375](https://github.com/mark-brannan/languette/issues/375)) ([#417](https://github.com/mark-brannan/languette/issues/417)) ([e27a7d5](https://github.com/mark-brannan/languette/commit/e27a7d5bdb37c9e7b4d366efb57f0e9b0cc6eaff))


### Documentation

* **design:** who the verdict tells, and one spend after it ([#409](https://github.com/mark-brannan/languette/issues/409)) ([2d6d977](https://github.com/mark-brannan/languette/commit/2d6d977680ff61119d5f8b9aca7f5ebe34fad25e))

## [0.0.25](https://github.com/mark-brannan/languette/compare/v0.0.24...v0.0.25) (2026-11-12)


### Features

* **ask-first:** a user list beside the repo's, and except words ([#414](https://github.com/mark-brannan/languette/issues/414)) ([a2ad15f](https://github.com/mark-brannan/languette/commit/a2ad15f3cdaa41c4480c343969d159ae092dd49d))
* **verdict:** an unattended ask's deny leaves the call to the user ([#413](https://github.com/mark-brannan/languette/issues/413)) ([fb21a8b](https://github.com/mark-brannan/languette/commit/fb21a8b4c336c7e25310bbc297c5a4f68ca8ffe9))


### Documentation

* **decisions:** a repo rule's why stays agent-facing, bounded ([#415](https://github.com/mark-brannan/languette/issues/415)) ([09b5677](https://github.com/mark-brannan/languette/commit/09b56772171a8ff71fb1e060509601d67922868f))

## [0.0.24](https://github.com/mark-brannan/languette/compare/v0.0.23...v0.0.24) (2026-11-12)


### Bug Fixes

* **approvals:** read who spent a yes from the transcripts alone ([#410](https://github.com/mark-brannan/languette/issues/410)) ([2210528](https://github.com/mark-brannan/languette/commit/22105280b8a593314bf39720a1801b947511ae6c))

## [0.0.23](https://github.com/mark-brannan/languette/compare/v0.0.22...v0.0.23) (2026-11-12)


### Features

* **guard-signed-comments:** signed_comments_mcp setting for MCP comment posts ([#408](https://github.com/mark-brannan/languette/issues/408)) ([9fd4cb0](https://github.com/mark-brannan/languette/commit/9fd4cb0a902b02a8ccd36c83dc67ce3bb5a0e009))

## [0.0.22](https://github.com/mark-brannan/languette/compare/v0.0.21...v0.0.22) (2026-11-12)


### Bug Fixes

* **scan:** three probed faults in the shell-reading layer, and its small readers folded ([#375](https://github.com/mark-brannan/languette/issues/375)) ([#402](https://github.com/mark-brannan/languette/issues/402)) ([68a89e0](https://github.com/mark-brannan/languette/commit/68a89e0b0529c0fe05d18b153898bf69d6b254ac))

## [0.0.21](https://github.com/mark-brannan/languette/compare/v0.0.20...v0.0.21) (2026-11-11)


### Documentation

* list everything languette writes, and hold today's read-after-writes ([#368](https://github.com/mark-brannan/languette/issues/368)) ([#399](https://github.com/mark-brannan/languette/issues/399)) ([892bbe6](https://github.com/mark-brannan/languette/commit/892bbe601a560559ae27b2b08630982512a845fb))
* **research:** state read after write, file by file ([#368](https://github.com/mark-brannan/languette/issues/368)) ([#393](https://github.com/mark-brannan/languette/issues/393)) ([99c5444](https://github.com/mark-brannan/languette/commit/99c5444918d52cee02eda7d49c742e3acde5937d))


### Dependencies

* bump coverage from 7.17.0 to 7.17.2 in the dev-dependencies group ([#405](https://github.com/mark-brannan/languette/issues/405)) ([5f34d23](https://github.com/mark-brannan/languette/commit/5f34d234fa815ef4c05d9d60bf7643fd53f90ecf))

## [0.0.20](https://github.com/mark-brannan/languette/compare/v0.0.19...v0.0.20) (2026-11-11)


### Documentation

* research a human-only why for a repo rule's denial ([#388](https://github.com/mark-brannan/languette/issues/388)) ([eed4067](https://github.com/mark-brannan/languette/commit/eed40675f94446330da3d00c8a79fc995321848f))
* **research:** the settings that govern the guards ([#389](https://github.com/mark-brannan/languette/issues/389)) ([275665b](https://github.com/mark-brannan/languette/commit/275665be3a56bcc0d3bad82e163c91ac147811b9))
* **security:** one test for what counts as a vulnerability ([#391](https://github.com/mark-brannan/languette/issues/391)) ([66e17a0](https://github.com/mark-brannan/languette/commit/66e17a0f2339bbfeb1d6f6274333f08b53101c50))

## [0.0.19](https://github.com/mark-brannan/languette/compare/v0.0.18...v0.0.19) (2026-11-10)


### Features

* languette config, and the doctor judges every config ([#371](https://github.com/mark-brannan/languette/issues/371)) ([7cb6452](https://github.com/mark-brannan/languette/commit/7cb6452756237fab28ed7f588bd336294a8cadd2))


### Documentation

* **readme:** say how languette and a sandbox differ ([#386](https://github.com/mark-brannan/languette/issues/386)) ([aba2521](https://github.com/mark-brannan/languette/commit/aba2521ab8e9b21c10f4b34ebde358c52dad5e8a))
* security policy, contributing guide, classifiers, one plugin description ([#369](https://github.com/mark-brannan/languette/issues/369)) ([ca5cb2e](https://github.com/mark-brannan/languette/commit/ca5cb2e4cf582985ed5c6c90fa584d0f861c9bf8))
* tighten the security policy and the contributing guide ([#382](https://github.com/mark-brannan/languette/issues/382)) ([3fbb3cd](https://github.com/mark-brannan/languette/commit/3fbb3cd9e66b7a194cb4426a06caaadba7c078de))

## [0.0.18](https://github.com/mark-brannan/languette/compare/v0.0.17...v0.0.18) (2026-11-10)


### Bug Fixes

* **guard-git-stacked-base:** read --delete by prefix and -d inside a cluster ([#373](https://github.com/mark-brannan/languette/issues/373)) ([28c9be6](https://github.com/mark-brannan/languette/commit/28c9be6605b42285ba82d72d3ab9cd35a25f78c4))
* **guard-private-terms:** judge a body the command reassigns, rewrites or sends as a graphql input ([#377](https://github.com/mark-brannan/languette/issues/377)) ([e70d0ed](https://github.com/mark-brannan/languette/commit/e70d0ede3af2ea7b2ccdd3d603b574e9531b0592))
* **guard-worktrees:** find checkout and switch as git's subcommand, not as any word ([#374](https://github.com/mark-brannan/languette/issues/374)) ([9897cd7](https://github.com/mark-brannan/languette/commit/9897cd7b6fca3e39fa248f4eba8bf09c568d09f3))
* **run:** fail closed on a guard crash in a state event, and on any unreadable payload ([#376](https://github.com/mark-brannan/languette/issues/376)) ([6c41517](https://github.com/mark-brannan/languette/commit/6c415179a8bb7350722ff4ac6897396ccde97a20))


### Documentation

* **readme:** a quality pass on the sections below the introduction ([#381](https://github.com/mark-brannan/languette/issues/381)) ([68a1504](https://github.com/mark-brannan/languette/commit/68a15041720bc8f7a8f5db1aa2b572732d071737))

## [0.0.17](https://github.com/mark-brannan/languette/compare/v0.0.16...v0.0.17) (2026-11-06)


### Features

* **ask-first:** resolve a listed script where the command runs it ([#363](https://github.com/mark-brannan/languette/issues/363)) ([f8597cf](https://github.com/mark-brannan/languette/commit/f8597cf35713438937abb2e3449026a78d9cce4e))

## [0.0.16](https://github.com/mark-brannan/languette/compare/v0.0.15...v0.0.16) (2026-11-06)


### Features

* **guards:** GitLab rows for six GitHub-reading guards ([#357](https://github.com/mark-brannan/languette/issues/357)) ([699d38a](https://github.com/mark-brannan/languette/commit/699d38ab88edcd5152c5f6dbadc26eaacfcae78e))
* **run:** spend the user's approval once, after the verdict ([#358](https://github.com/mark-brannan/languette/issues/358)) ([bb76d28](https://github.com/mark-brannan/languette/commit/bb76d2874ca7fc13ef2e7c76e50364e7de94c060))

## [0.0.15](https://github.com/mark-brannan/languette/compare/v0.0.14...v0.0.15) (2026-11-05)


### Features

* **install:** a devcontainer feature, and languette uninstall ([#355](https://github.com/mark-brannan/languette/issues/355)) ([87369cd](https://github.com/mark-brannan/languette/commit/87369cd5ce23c6cb928073a6d177f6d7b235d263))


### Dependencies

* bump the dev-dependencies group with 2 updates ([#351](https://github.com/mark-brannan/languette/issues/351)) ([a307384](https://github.com/mark-brannan/languette/commit/a3073840689a8cf099ed584d559c7118cbceb957))

## [0.0.14](https://github.com/mark-brannan/languette/compare/v0.0.13...v0.0.14) (2026-11-02)


### Features

* **guard-private-terms:** SessionStart writes the default redacted terms file when none is there ([#338](https://github.com/mark-brannan/languette/issues/338)) ([6d14a9c](https://github.com/mark-brannan/languette/commit/6d14a9c2b3f1d5c8ff8b5cd7eaa3531fca5f63f6))
* **guard-worktrees:** checkout-home asks on rcup -f, rcdn, homeshick link --force, dotbot -c and home-manager switch and uninstall ([#333](https://github.com/mark-brannan/languette/issues/333)) ([0594e93](https://github.com/mark-brannan/languette/commit/0594e93740a458e3172ea83b7b2e4b19f5d491cd))

## [0.0.13](https://github.com/mark-brannan/languette/compare/v0.0.12...v0.0.13) (2026-11-02)


### Features

* **guard-signed-comments:** require a bot identity as well as the signature ([#341](https://github.com/mark-brannan/languette/issues/341)) ([a2f4ea8](https://github.com/mark-brannan/languette/commit/a2f4ea84ad7176b39231dc7bce8116c35e256bd4))
* **guards:** forges as rows, GitLab first: detection, forge-api, glab issue writes ([#336](https://github.com/mark-brannan/languette/issues/336)) ([418146e](https://github.com/mark-brannan/languette/commit/418146e7b78fab2c0c75fe48ffa1101ce9afca4a))
* **guards:** name the remote HEAD's branch in the worktree recipe ([#327](https://github.com/mark-brannan/languette/issues/327)) ([2c229f9](https://github.com/mark-brannan/languette/commit/2c229f9050fd8bda017859e02659cedd5fc0a04a))
* **guards:** read the repo's remote from the branch's upstream ([#323](https://github.com/mark-brannan/languette/issues/323)) ([f906f6d](https://github.com/mark-brannan/languette/commit/f906f6d5a5ac578cda352e7abdbf5e07eeb7ed74))
* **guards:** signed-comments options default empty ([#325](https://github.com/mark-brannan/languette/issues/325)) ([599fe1a](https://github.com/mark-brannan/languette/commit/599fe1ab6c6ab267691544abdd5d1595c681a6dc))
* **prose-budget:** make the prose-budget commit warning opt-in ([#324](https://github.com/mark-brannan/languette/issues/324)) ([fd5f86d](https://github.com/mark-brannan/languette/commit/fd5f86d9153d0ea42f78144bb5b9d9427dc1c00c))
* **verdict:** end a deny of a chained command with the chain footer ([#331](https://github.com/mark-brannan/languette/issues/331)) ([302e254](https://github.com/mark-brannan/languette/commit/302e254319cd30ece93923ec3bad4ade5b815945))


### Bug Fixes

* **guards:** drop pray from the MCP write verbs ([#319](https://github.com/mark-brannan/languette/issues/319)) ([221cfdb](https://github.com/mark-brannan/languette/commit/221cfdb8e27188e2ceafda8d7c89b92edfece97c)), closes [#278](https://github.com/mark-brannan/languette/issues/278)
* **paths:** read the host's configuration directory from CLAUDE_CONFIG_DIR ([#322](https://github.com/mark-brannan/languette/issues/322)) ([57c2240](https://github.com/mark-brannan/languette/commit/57c224073b4b606533a5b3f5f71199223e8b5740)), closes [#278](https://github.com/mark-brannan/languette/issues/278)


### Documentation

* **decisions:** a hook writes the default redacted terms file when none is there ([#334](https://github.com/mark-brannan/languette/issues/334)) ([1c660b2](https://github.com/mark-brannan/languette/commit/1c660b2296ac4be8d70e2db8e1ed813ddd4f264d))
* **decisions:** backups family defaults to block, no approve button ([#337](https://github.com/mark-brannan/languette/issues/337)) ([9bd304e](https://github.com/mark-brannan/languette/commit/9bd304e7cafb71b38d196446548129921210fc58))
* **decisions:** guard-sudo and deny-always enter by [#198](https://github.com/mark-brannan/languette/issues/198) stage 2 ([#316](https://github.com/mark-brannan/languette/issues/316)) ([98decb3](https://github.com/mark-brannan/languette/commit/98decb36a7205d8dc50b4da42159759375744589))
* **messages:** list the message catalog by code prefix ([#320](https://github.com/mark-brannan/languette/issues/320)) ([05c7935](https://github.com/mark-brannan/languette/commit/05c7935ba9171f3b827b7bb970301fe433c92284))
* privacy statement and support contact for the plugin directory ([#328](https://github.com/mark-brannan/languette/issues/328)) ([36a9bc1](https://github.com/mark-brannan/languette/commit/36a9bc1d5f078e7499ae650d207b0cf692889808))
* **readme:** say it is beta, fails closed without python3, and denies unanswered asks ([#335](https://github.com/mark-brannan/languette/issues/335)) ([8e8ba74](https://github.com/mark-brannan/languette/commit/8e8ba743df256e70f0180f656cb5abe4872314f8))
* **readme:** state the per-call hook latency, measured ([#329](https://github.com/mark-brannan/languette/issues/329)) ([6fe4447](https://github.com/mark-brannan/languette/commit/6fe4447ec9456e97ce0e7218cf1afd3a97f5370f))
* **research:** measure the record as command history, and draft the cost rules ([#321](https://github.com/mark-brannan/languette/issues/321)) ([1bed7d2](https://github.com/mark-brannan/languette/commit/1bed7d29947094cfd4c3b89066d1a75613cba928))

## [0.0.12](https://github.com/mark-brannan/languette/compare/v0.0.11...v0.0.12) (2026-10-31)


### Features

* **engine:** deny-always and guard-sudo as rule sets alone, with the engine that reads them ([#314](https://github.com/mark-brannan/languette/issues/314)) ([2a0d635](https://github.com/mark-brannan/languette/commit/2a0d6351d489437227ef9d0d61825c75611beed7))
* **guards:** read the default branch and remote from the remote HEAD ref ([#313](https://github.com/mark-brannan/languette/issues/313)) ([b903d25](https://github.com/mark-brannan/languette/commit/b903d253d34f6bc6b9e50137f85f8572954c5866))

## [0.0.11](https://github.com/mark-brannan/languette/compare/v0.0.10...v0.0.11) (2026-10-30)


### Features

* **install:** write the default redacted terms file when there is none ([#308](https://github.com/mark-brannan/languette/issues/308)) ([648a194](https://github.com/mark-brannan/languette/commit/648a194174d112499d658696bb072d83a6c996ce))


### Bug Fixes

* **paths:** read the agent's own scratch and worktree roots from the host ([#311](https://github.com/mark-brannan/languette/issues/311)) ([c24b2b3](https://github.com/mark-brannan/languette/commit/c24b2b3c65ec611e25de38d4a551b6779951ad51))

## [0.0.10](https://github.com/mark-brannan/languette/compare/v0.0.9...v0.0.10) (2026-10-28)


### Features

* **doctor:** one row per forge client installed, gh first ([#289](https://github.com/mark-brannan/languette/issues/289)) ([aa5d424](https://github.com/mark-brannan/languette/commit/aa5d424dae282cedf70aac1bca31f1ccfd25feac))
* **doctor:** the spec'd rows, terms rows, the terms inits and restore, stdin --redact ([#305](https://github.com/mark-brannan/languette/issues/305)) ([c846d28](https://github.com/mark-brannan/languette/commit/c846d28985ba7707bcdd9c6a9b53e3e34221b6e8))
* **guard-git-work-loss:** ask on stow --adopt ([#296](https://github.com/mark-brannan/languette/issues/296)) ([ddb59fc](https://github.com/mark-brannan/languette/commit/ddb59fcb32e7e7a8d44b4b7fef6e42e6cf4e45f7))
* **guard-worktrees:** checkout-home asks on chezmoi's forced apply, destroy and purge ([#295](https://github.com/mark-brannan/languette/issues/295)) ([98ba2e4](https://github.com/mark-brannan/languette/commit/98ba2e40cf2cd16728a254d381ef82ff5d5d4ed3))


### Bug Fixes

* **guards:** mask the command quoted in guard deny reasons ([#307](https://github.com/mark-brannan/languette/issues/307)) ([b44865a](https://github.com/mark-brannan/languette/commit/b44865a3f91f382911ea0411badfa23205b1d075))


### Documentation

* **budgets:** raise the README line cap to 470 ([#302](https://github.com/mark-brannan/languette/issues/302)) ([06185a1](https://github.com/mark-brannan/languette/commit/06185a15f698a502680b4292d8dd533aa394450e))
* **budgets:** raise the section cap to 360 ([#304](https://github.com/mark-brannan/languette/issues/304)) ([46d9539](https://github.com/mark-brannan/languette/commit/46d9539984295f1f2c870c1749e01300d1738386))
* **doctor:** spec the output rows, terms rows, the terms inits and restore, and stdin --redact ([#301](https://github.com/mark-brannan/languette/issues/301)) ([7506ced](https://github.com/mark-brannan/languette/commit/7506cedc2f033e8e83bec29f2a2ae116ceca1a43))
* **doctor:** trim four words from What it does ([#303](https://github.com/mark-brannan/languette/issues/303)) ([1553dc7](https://github.com/mark-brannan/languette/commit/1553dc748d4fcbdcc4b8b1bf3a084784db995a06))
* **install:** run main or a checkout, scan examples, a config design ([#300](https://github.com/mark-brannan/languette/issues/300)) ([9d0fbca](https://github.com/mark-brannan/languette/commit/9d0fbcad85d9e2e4b7a976516fbc164cf8a68650))
* **private-terms:** spec anonymize and hard block as two behaviours ([#290](https://github.com/mark-brannan/languette/issues/290)) ([98b2dad](https://github.com/mark-brannan/languette/commit/98b2dad87cb0a952b9228fd727e6c142af5c393e))

## [0.0.9](https://github.com/mark-brannan/languette/compare/v0.0.8...v0.0.9) (2026-10-27)


### Bug Fixes

* **guards:** a Need the world cannot answer, and recursive-delete follows env -C like its siblings ([#282](https://github.com/mark-brannan/languette/issues/282)) ([3bc8c7b](https://github.com/mark-brannan/languette/commit/3bc8c7b72832807a4b167aa2901c96e3785c51b5))


### Documentation

* **design:** one rules engine for every guard ([#285](https://github.com/mark-brannan/languette/issues/285)) ([c3b35eb](https://github.com/mark-brannan/languette/commit/c3b35eba31188ee5d61eacaf1f6c5d791b055be0))

## [0.0.8](https://github.com/mark-brannan/languette/compare/v0.0.7...v0.0.8) (2026-10-27)


### Features

* **install:** `languette install` wires Claude Code through its plugin marketplace ([#273](https://github.com/mark-brannan/languette/issues/273)) ([bfedca8](https://github.com/mark-brannan/languette/commit/bfedca8c9abffb525d2046545029ea64a2bec1b1))
* **worktrees:** a checkout whose directory can't be resolved passes with a note from the session's own worktree ([#268](https://github.com/mark-brannan/languette/issues/268)) ([fb6c39e](https://github.com/mark-brannan/languette/commit/fb6c39e85239f8ecafed83d994a661cb302a9e05))


### Bug Fixes

* **guard-git-work-loss:** add -A with paths and reset to own remote, in agent worktrees only ([#267](https://github.com/mark-brannan/languette/issues/267)) ([8fda807](https://github.com/mark-brannan/languette/commit/8fda807535deca72403eb3c019ec0a0a609fd759))
* **scan:** one command-rule loader and matcher; ask-first rejects unknown keys and accepts flags ([#272](https://github.com/mark-brannan/languette/issues/272)) ([ee8e5ad](https://github.com/mark-brannan/languette/commit/ee8e5ad7cd3167772b66606949feabebcb2a07db))


### Documentation

* **design:** guard rules, the path from today's guards to the engines ([#270](https://github.com/mark-brannan/languette/issues/270)) ([f5fe815](https://github.com/mark-brannan/languette/commit/f5fe81514cd6555cc5405eeff1c7813a680dac0f))
* **design:** the doctor and the install ([#274](https://github.com/mark-brannan/languette/issues/274)) ([75e9c60](https://github.com/mark-brannan/languette/commit/75e9c60e6c61d5298265f58cc62d35f483cd3d99))

## [0.0.7](https://github.com/mark-brannan/languette/compare/v0.0.6...v0.0.7) (2026-10-26)


### Features

* **guard-git-work-loss:** --force-with-lease to main asks instead of denying ([#258](https://github.com/mark-brannan/languette/issues/258)) ([c5422bb](https://github.com/mark-brannan/languette/commit/c5422bbefc2bb89418560cb5c44744341ada4c2b))
* **guard-review-threads:** a review_thread_logins setting names the logins whose reply counts ([#256](https://github.com/mark-brannan/languette/issues/256)) ([6b847a4](https://github.com/mark-brannan/languette/commit/6b847a4b422fd4c3747efbf6118b394556f4e2f6))
* **protected-services:** deny service, pkill and killall stops of a listed unit ([#263](https://github.com/mark-brannan/languette/issues/263)) ([c957187](https://github.com/mark-brannan/languette/commit/c957187b346dcfcc0281ab55fced9ff41dd2280c))


### Bug Fixes

* **guards:** --work-tree alone no longer pins; discards pass on a clean tree ([#254](https://github.com/mark-brannan/languette/issues/254)) ([0394a24](https://github.com/mark-brannan/languette/commit/0394a2483526df88267c37a8ab22f4485c82e749))
* **private-terms:** rewrite a home path in the posted text alone, and ask ([#264](https://github.com/mark-brannan/languette/issues/264)) ([01a75a0](https://github.com/mark-brannan/languette/commit/01a75a0fca15ea6945bdd00fdcbd58b5e663345b))
* **verdict:** an ask with no one to answer it is a deny that names the guard ([#260](https://github.com/mark-brannan/languette/issues/260)) ([557accc](https://github.com/mark-brannan/languette/commit/557accca6b70295bdaddf41f3e3df6a97c4c7017))


### Documentation

* **design:** gather runs guard by guard; verdict takes the mode ([#262](https://github.com/mark-brannan/languette/issues/262)) ([d3c6aea](https://github.com/mark-brannan/languette/commit/d3c6aeaee6919ac60dacfa9d72970192e00a0e92))
* **features:** restore the why of six guard features ([#257](https://github.com/mark-brannan/languette/issues/257)) ([b9566e8](https://github.com/mark-brannan/languette/commit/b9566e8249db7232f9bcab508548516ff3e246e0))
* **research:** a cheap cost estimate for a Bash command ([#261](https://github.com/mark-brannan/languette/issues/261)) ([3cd9549](https://github.com/mark-brannan/languette/commit/3cd95497abdf2ddd642bd94912ea19b967e4cc58))

## [0.0.6](https://github.com/mark-brannan/languette/compare/v0.0.5...v0.0.6) (2026-10-24)


### Bug Fixes

* **guards:** normalise the gh api endpoint before matching; a heredoc counts only when it is the path's one write ([#243](https://github.com/mark-brannan/languette/issues/243)) ([c9eaf97](https://github.com/mark-brannan/languette/commit/c9eaf97023da1bba7635b465c4c60514e4065685))


### Documentation

* **design:** portability rules ([#247](https://github.com/mark-brannan/languette/issues/247)) ([28a5386](https://github.com/mark-brannan/languette/commit/28a5386ea7ae31cc7a3acf2bb348a179d4c4654e))
* **research:** guards other agent-safety tools ship that languette lacks ([#253](https://github.com/mark-brannan/languette/issues/253)) ([98fb2ba](https://github.com/mark-brannan/languette/commit/98fb2ba191446b0b5168ac3e1cb923bdfdccc26f))
* **research:** SQL-level scan for DROP, TRUNCATE and other DDL ([#158](https://github.com/mark-brannan/languette/issues/158)) ([#241](https://github.com/mark-brannan/languette/issues/241)) ([c440bb5](https://github.com/mark-brannan/languette/commit/c440bb550f88af293b6559a839f12d86ba786707))

## [0.0.5](https://github.com/mark-brannan/languette/compare/v0.0.4...v0.0.5) (2026-10-24)


### Features

* **guard-bypass-labels:** default to no guarded labels; churn-ok and mixed-loops-ok are the driver's ([#236](https://github.com/mark-brannan/languette/issues/236)) ([a81b46f](https://github.com/mark-brannan/languette/commit/a81b46f701accb93e2a9a12b881b672d2ecfbcef))


### Bug Fixes

* **guard-bypass-ruleset:** a flag value named merge is not a pr merge ([#234](https://github.com/mark-brannan/languette/issues/234)) ([d18c041](https://github.com/mark-brannan/languette/commit/d18c041a24f363b5c250f468963f75a113c348bd))
* **guard-worktrees:** a worktree the session adds is its own ([#238](https://github.com/mark-brannan/languette/issues/238)) ([ba951de](https://github.com/mark-brannan/languette/commit/ba951de7d2f09e547e7024f1a8e86485de286c1a))


### Documentation

* comments, specs and metadata speak of the maintainer and decisions, not one workflow ([#240](https://github.com/mark-brannan/languette/issues/240)) ([97777e3](https://github.com/mark-brannan/languette/commit/97777e3c14f39147774e23089810e769aad70ed8))
* **decisions:** the decisions file names the maintainer once, in its header ([#239](https://github.com/mark-brannan/languette/issues/239)) ([f73ab26](https://github.com/mark-brannan/languette/commit/f73ab263b0446571dc2ad81a386cbe63d36929f0))

## [0.0.4](https://github.com/mark-brannan/languette/compare/v0.0.3...v0.0.4) (2026-10-15)


### Bug Fixes

* decode ANSI-C quoting in the scanner ([#212](https://github.com/mark-brannan/languette/issues/212)) ([#221](https://github.com/mark-brannan/languette/issues/221)) ([1a7e5e1](https://github.com/mark-brannan/languette/commit/1a7e5e1cde38a07c2bc3266c137a3e9bc3b23c47))
* **scan:** a heredoc fed to a shell is queued as executed text ([#220](https://github.com/mark-brannan/languette/issues/220)) ([4826c35](https://github.com/mark-brannan/languette/commit/4826c355c74feb5b3f84e13d83201d33743270ae))

## [0.0.3](https://github.com/mark-brannan/languette/compare/v0.0.2...v0.0.3) (2026-10-14)


### Features

* **guard-duplicate-prs:** a second PR on an issue an open PR already closes ([#125](https://github.com/mark-brannan/languette/issues/125)) ([2964565](https://github.com/mark-brannan/languette/commit/2964565d0ff792580be2dc36e9cc63ef3a0d34a7))
* **guard-github-issues:** a yes through AskUserQuestion opens a shut door once ([#202](https://github.com/mark-brannan/languette/issues/202)) ([ffab211](https://github.com/mark-brannan/languette/commit/ffab211740bc00693a5c01c26fc4bb9c864d4ca9))
* **guard-review-threads:** a bot's thread is resolved only on a fix or a record ([#118](https://github.com/mark-brannan/languette/issues/118)) ([8f6a459](https://github.com/mark-brannan/languette/commit/8f6a459901203e41a17aafb3b8fe15aae2276384))
* **guard-signed-comments:** a comment an agent posts to GitHub is signed as an agent's ([#119](https://github.com/mark-brannan/languette/issues/119)) ([eb9527f](https://github.com/mark-brannan/languette/commit/eb9527f14095c19d95193b37f2b5964c095831d9))
* **guards:** guard-host-availability denies SysV service stop and restart ([#185](https://github.com/mark-brannan/languette/issues/185)) ([fb0eee8](https://github.com/mark-brannan/languette/commit/fb0eee87d71d94b6a834267ce631f33d77ee90e6))


### Performance

* **hooks:** one hooks.json entry per event ([#209](https://github.com/mark-brannan/languette/issues/209)) ([eacc6de](https://github.com/mark-brannan/languette/commit/eacc6deb054e9cc41de42ff66f8668f18acd42a0))


### Documentation

* **decisions:** new guards build on the shared layer first ([#200](https://github.com/mark-brannan/languette/issues/200)) ([730725e](https://github.com/mark-brannan/languette/commit/730725e9b2c58e2235b6d727f8dacd869277079e))
* **design:** guard rules, four engines a guard is written on ([#199](https://github.com/mark-brannan/languette/issues/199)) ([5b951ce](https://github.com/mark-brannan/languette/commit/5b951cef706986492bc3dfc206cab338477de501))
* **research:** cluster the regex guard's git and GitHub rules beside ours by harm ([#134](https://github.com/mark-brannan/languette/issues/134)) ([#187](https://github.com/mark-brannan/languette/issues/187)) ([30bff66](https://github.com/mark-brannan/languette/commit/30bff66dd4292721327c7255f6d25bd73368bcf3))

## [0.0.2](https://github.com/mark-brannan/languette/compare/v0.0.1...v0.0.2) (2026-10-10)


### Features

* **scan:** `languette scan` reads a command as the guards do, for an outside hook (experimental, v0.1-alpha) ([#175](https://github.com/mark-brannan/languette/issues/175)) ([6611cbe](https://github.com/mark-brannan/languette/commit/6611cbec885ddb5a63bc0376b0f5c2fb0c67e28d))


### Bug Fixes

* **record:** mask with the shared secret detector ([#173](https://github.com/mark-brannan/languette/issues/173)) ([20184ab](https://github.com/mark-brannan/languette/commit/20184ab7327b897fc4f75029d85b19ed60945bf2))
* **scan:** a heredoc opener's line runs past a backslash continuation and an open quote ([#174](https://github.com/mark-brannan/languette/issues/174)) ([5382255](https://github.com/mark-brannan/languette/commit/53822556e3393ddc102456f07f55edecde82a910))


### Documentation

* **decisions:** ship by merging the release PR; titles carry a conventional type ([#177](https://github.com/mark-brannan/languette/issues/177)) ([0e8d19b](https://github.com/mark-brannan/languette/commit/0e8d19be10770597721c7a231584b8fc76db8a93))

## 0.0.1 (2026-10-10)


### Features

* **ask-first:** deny repo-listed costly commands until the user approves one run ([#23](https://github.com/mark-brannan/languette/issues/23)) ([0cf7e04](https://github.com/mark-brannan/languette/commit/0cf7e0462cc957916c15778eaa417a8d825203e0))


### Dependencies

* Dependabot bumps the test tools weekly and the actions monthly ([#156](https://github.com/mark-brannan/languette/issues/156)) ([96c6de1](https://github.com/mark-brannan/languette/commit/96c6de1f46ebf5ac30113e926d966ed56f720a52))


### Documentation

* record the ask-first config rulings ([#26](https://github.com/mark-brannan/languette/issues/26)) ([d53d974](https://github.com/mark-brannan/languette/commit/d53d974844dc717df27b004ce46224f327407905))
* state the shape of a strong guard and the scenario-based contract ([#28](https://github.com/mark-brannan/languette/issues/28)) ([aaa0518](https://github.com/mark-brannan/languette/commit/aaa0518c997ef87344f37daf898959abe6fc0fe9))
* the guard pipeline design, and its ruling in decisions.md ([#86](https://github.com/mark-brannan/languette/issues/86)) ([c3bbef7](https://github.com/mark-brannan/languette/commit/c3bbef71d172332d89d8d56d5b82af97aeaa8e06))
