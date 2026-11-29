# How recommendations work

hints suggests artists you don't have yet, based on the music you listen to and own.

1. **Starting artists.** The top artists by listens. If you have no listens yet, the top artists
   by tracks in your library are used. The top 50 are used by default (`TOP_N`).
2. **Similar artists.** Each starting artist's similar artists come from Last.fm. Results are cached
   for 30 days, so repeat refreshes are quick and use few requests.
3. **Scoring.** Each suggestion scores `weight × match` for every starting artist that suggests it.
   The weight is `log(1 + tracks)`, so artists you play a lot count more, with diminishing returns.
   Artists suggested by several of your artists rank higher.
4. **Filtering.** Artists already in your library are never suggested. Hidden artists are never
   suggested again.
5. **Feedback.** Liked artists count as starting artists in the next refresh. Hidden artists stay
   hidden. The top 100 suggestions are kept as new.

Each suggestion lists the artists that caused it (`Because you have …`).

Refresh with `hints refresh`, or press `r` in the terminal app.
