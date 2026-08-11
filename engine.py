"""
Texas Hold'em Poker Engine — State-driven, no I/O.
Designed for GUI consumption. All game state is queryable via get_state().
"""

import random
from collections import Counter

SUITS = ["Hearts", "Diamonds", "Clubs", "Spades"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
RANK_VALUES = {r: i for i, r in enumerate(RANKS)}
SUIT_SYMBOLS = {"Hearts": "♥", "Diamonds": "♦", "Clubs": "♣", "Spades": "♠"}


class Card:
    def __init__(self, rank, suit):
        self.rank = rank
        self.suit = suit

    def short(self):
        return f"{self.rank}{SUIT_SYMBOLS[self.suit]}"

    def to_dict(self):
        return {"rank": self.rank, "suit": self.suit, "symbol": SUIT_SYMBOLS[self.suit], "short": self.short()}


class Deck:
    def __init__(self):
        self.cards = [Card(r, s) for s in SUITS for r in RANKS]
        random.shuffle(self.cards)

    def draw(self):
        return self.cards.pop() if self.cards else None


class HandEvaluator:
    @staticmethod
    def _combinations(cards, k):
        if k == 0:
            yield []
            return
        for i in range(len(cards) - k + 1):
            for combo in HandEvaluator._combinations(cards[i + 1:], k - 1):
                yield [cards[i]] + combo

    @staticmethod
    def _eval5(hand):
        ranks = sorted([RANK_VALUES[c.rank] for c in hand], reverse=True)
        suits = [c.suit for c in hand]
        is_flush = len(set(suits)) == 1

        unique_ranks = sorted(set(ranks), reverse=True)
        is_straight = False
        straight_high = 0
        if len(unique_ranks) == 5:
            if unique_ranks[0] - unique_ranks[4] == 4:
                is_straight = True
                straight_high = unique_ranks[0]
            elif unique_ranks == [12, 3, 2, 1, 0]:
                is_straight = True
                straight_high = 3

        rank_counts = Counter(ranks)
        counts = sorted(rank_counts.values(), reverse=True)
        most_common = rank_counts.most_common()

        if is_straight and is_flush:
            if straight_high == 12:
                return "Royal Flush", (9, straight_high)
            return "Straight Flush", (8, straight_high)
        if counts == [4, 1]:
            four = most_common[0][0]
            kicker = most_common[1][0]
            return "Four of a Kind", (7, four, kicker)
        if counts == [3, 2]:
            three = most_common[0][0]
            pair = most_common[1][0]
            return "Full House", (6, three, pair)
        if is_flush:
            return "Flush", (5, *ranks)
        if is_straight:
            return "Straight", (4, straight_high)
        if counts == [3, 1, 1]:
            three = most_common[0][0]
            kickers = sorted([most_common[1][0], most_common[2][0]], reverse=True)
            return "Three of a Kind", (3, three, *kickers)
        if counts == [2, 2, 1]:
            pairs = sorted([most_common[0][0], most_common[1][0]], reverse=True)
            kicker = most_common[2][0]
            return "Two Pair", (2, *pairs, kicker)
        if counts == [2, 1, 1, 1]:
            pair = most_common[0][0]
            kickers = sorted([most_common[1][0], most_common[2][0], most_common[3][0]], reverse=True)
            return "One Pair", (1, pair, *kickers)
        return "High Card", (0, *ranks)

    @staticmethod
    def evaluate(hole_cards, community_cards):
        all_cards = hole_cards + community_cards
        if len(all_cards) < 5:
            return "High Card", (0,), None
        best_name = None
        best_score = None
        best_five = None
        for combo in HandEvaluator._combinations(all_cards, 5):
            name, score = HandEvaluator._eval5(combo)
            if best_score is None or score > best_score:
                best_name = name
                best_score = score
                best_five = combo
        return best_name, best_score, best_five

    @staticmethod
    def compare(hole1, comm1, hole2, comm2):
        _, score1, _ = HandEvaluator.evaluate(hole1, comm1)
        _, score2, _ = HandEvaluator.evaluate(hole2, comm2)
        if score1 > score2:
            return 1
        elif score2 > score1:
            return 2
        return 0


class Player:
    def __init__(self, name, chips=1000, is_human=False):
        self.name = name
        self.is_human = is_human
        self.hole_cards = []
        self.chips = chips
        self.bet = 0
        self.total_bet_this_hand = 0
        self.folded = False
        self.all_in = False
        self.has_acted = False

    def reset_for_hand(self):
        self.hole_cards = []
        self.bet = 0
        self.total_bet_this_hand = 0
        self.folded = False
        self.all_in = False
        self.has_acted = False

    def reset_for_street(self):
        self.bet = 0
        self.has_acted = False

    def place_bet(self, amount):
        amount = min(amount, self.chips)
        self.chips -= amount
        self.bet += amount
        self.total_bet_this_hand += amount
        if self.chips == 0:
            self.all_in = True
        return amount


class TexasHoldem:
    SMALL_BLIND = 10
    BIG_BLIND = 20

    def __init__(self, num_players=4):
        self.players = [Player("Pip", is_human=True)]
        self.players.append(Player("Bramble"))
        self.players.append(Player("Thistle"))
        self.players.append(Player("Old Oak"))
        self.deck = None
        self.community = []
        self.pot = 0
        self.current_bet = 0
        self.dealer_pos = 0
        self.round_num = 0
        self.phase = "waiting"  # waiting, preflop, flop, turn, river, showdown, game_over
        self.log = []
        self.winners = []
        self.showdown_info = None
        self.current_player_idx = None
        self._needs_action = False

    def _add_log(self, msg):
        self.log.append(msg)

    def _cards_to_dict(self, cards, reveal=True):
        if not reveal:
            return [{"rank": "?", "suit": "?", "symbol": "?", "short": "??"} for _ in cards]
        return [c.to_dict() for c in cards]

    def _log_bet(self, player, action, amount):
        suffix = " (all-in!)" if player.all_in else ""
        self._add_log(f"{player.name} {action} {amount} acorns{suffix}")

    def start_new_hand(self):
        """Begin a new hand — deal cards, post blinds, start preflop betting."""
        # Remove broke players
        active = [p for p in self.players if p.chips > 0]
        if len(active) <= 1 or self.players[0].chips <= 0:
            self.phase = "game_over"
            self._add_log("Game over!")
            return

        self.round_num += 1
        self.deck = Deck()
        self.community = []
        self.pot = 0
        self.current_bet = 0
        self.winners = []
        self.showdown_info = None
        self._needs_action = False

        for p in self.players:
            p.reset_for_hand()

        # Advance dealer button
        if self.round_num > 1:
            self.dealer_pos = self._next_active_player(self.dealer_pos)

        # Deal hole cards
        for _ in range(2):
            for p in self.players:
                if p.chips > 0:
                    p.hole_cards.append(self.deck.draw())

        self._add_log(f"─── Hand {self.round_num} ───")
        self._add_log(f"Dealer: {self.players[self.dealer_pos].name}")

        # Post blinds
        sb_pos = self._next_active_player(self.dealer_pos)
        bb_pos = self._next_active_player(sb_pos)

        sb = self.players[sb_pos]
        sb_amt = sb.place_bet(self.SMALL_BLIND)
        self.pot += sb_amt
        self._add_log(f"{sb.name} posts small blind ({sb_amt} acorns)")

        bb = self.players[bb_pos]
        bb_amt = bb.place_bet(self.BIG_BLIND)
        self.pot += bb_amt
        self._add_log(f"{bb.name} posts big blind ({bb_amt} acorns)")

        self.current_bet = self.BIG_BLIND
        self.phase = "preflop"

        # Preflop: action starts left of big blind (UTG)
        self.current_player_idx = self._next_active_player(bb_pos)
        self._needs_action = True

        # If the current player is an AI, auto-advance
        self._auto_advance()

    def _next_active_player(self, pos):
        n = len(self.players)
        for offset in range(1, n + 1):
            idx = (pos + offset) % n
            if not self.players[idx].folded and self.players[idx].chips > 0:
                return idx
        return pos

    def _auto_advance(self):
        """Process AI actions automatically until it's the human's turn or betting is complete."""
        if not self._needs_action:
            return
        if self.current_player_idx is None:
            return

        while self._needs_action:
            p = self.players[self.current_player_idx]
            if p.folded or p.all_in or p.chips <= 0:
                self._advance_to_next_player()
                continue
            if p.is_human:
                return  # Wait for human input
            self._ai_action(p)
            self._advance_to_next_player()

    def _advance_to_next_player(self):
        """Move to the next player who needs to act, or advance the street/hand."""
        # Check if hand is over (all but one folded)
        non_folded = [p for p in self.players if not p.folded]
        if len(non_folded) <= 1:
            self._end_hand()
            return

        # Check if betting round is complete
        active = [p for p in self.players if not p.folded and not p.all_in and p.chips > 0]
        if len(active) <= 1:
            # Only one or zero players can still act — betting is effectively complete
            self._complete_betting_round()
            return

        all_acted = True
        for p in active:
            to_call = self.current_bet - p.bet
            if to_call > 0 or not p.has_acted:
                all_acted = False
                break

        if all_acted:
            self._complete_betting_round()
            return

        # Find next player to act
        n = len(self.players)
        start = (self.current_player_idx + 1) % n
        for offset in range(n):
            idx = (start + offset) % n
            p = self.players[idx]
            if p.folded or p.all_in or p.chips <= 0:
                continue
            to_call = self.current_bet - p.bet
            if to_call > 0 or not p.has_acted:
                self.current_player_idx = idx
                return

        # If we get here, betting is complete
        self._complete_betting_round()

    def _complete_betting_round(self):
        """Move to the next street."""
        if self.phase == "preflop":
            self._deal_community(3, "flop")
            self.phase = "flop"
        elif self.phase == "flop":
            self._deal_community(1, "turn")
            self.phase = "turn"
        elif self.phase == "turn":
            self._deal_community(1, "river")
            self.phase = "river"
        elif self.phase == "river":
            self._end_hand()
            return

        # Reset for new betting street
        for p in self.players:
            p.reset_for_street()
        self.current_bet = 0

        # Action starts left of dealer
        self.current_player_idx = self._next_active_player(self.dealer_pos)
        self._needs_action = True
        self._auto_advance()

    def _deal_community(self, count, label):
        self.deck.draw()  # burn card
        for _ in range(count):
            self.community.append(self.deck.draw())
        cards_str = ", ".join(c.short() for c in self.community)
        self._add_log(f"{label.capitalize()}: {cards_str}")

    def player_action(self, action, amount=0):
        """Human player performs an action. action = 'call', 'raise', 'fold', 'check', 'bet'."""
        if not self._needs_action:
            return
        p = self.players[self.current_player_idx]
        if not p.is_human:
            return

        to_call = self.current_bet - p.bet

        if action == "fold":
            p.folded = True
            p.has_acted = True
            self._add_log(f"{p.name} folds.")
        elif action == "check":
            if to_call > 0:
                return  # Can't check when there's a bet
            p.has_acted = True
            self._add_log(f"{p.name} checks.")
        elif action == "call":
            placed = p.place_bet(to_call)
            self.pot += placed
            p.has_acted = True
            self._add_log(f"{p.name} calls {placed}." + (" (all-in!)" if p.all_in else ""))
        elif action == "bet":
            # Bet when no current bet
            if self.current_bet > 0:
                return
            if amount < self.BIG_BLIND:
                amount = self.BIG_BLIND
            placed = p.place_bet(amount)
            self.pot += placed
            self.current_bet = p.bet
            p.has_acted = True
            self._mark_others_unacted(p)
            self._add_log(f"{p.name} bets {placed}." + (" (all-in!)" if p.all_in else ""))
        elif action == "raise":
            new_total = amount
            additional = new_total - p.bet
            if additional < 1 or additional > p.chips:
                return
            placed = p.place_bet(additional)
            self.pot += placed
            self.current_bet = p.bet
            p.has_acted = True
            self._mark_others_unacted(p)
            self._add_log(f"{p.name} raises to {p.bet}." + (" (all-in!)" if p.all_in else ""))

        self._advance_to_next_player()
        self._auto_advance()

    def _mark_others_unacted(self, acting_player):
        for p in self.players:
            if p is not acting_player and not p.folded and not p.all_in:
                p.has_acted = False

    # ── AI Logic ──

    def _ai_hand_strength(self, player):
        hole = player.hole_cards
        comm = self.community

        if not comm:
            r1, r2 = RANK_VALUES[hole[0].rank], RANK_VALUES[hole[1].rank]
            hi, lo = max(r1, r2), min(r1, r2)
            suited = hole[0].suit == hole[1].suit
            pair = r1 == r2

            if pair:
                strength = 0.5 + (hi / 12) * 0.4
            else:
                strength = (hi + lo) / 24
                if suited:
                    strength += 0.1
                if hi - lo == 1:
                    strength += 0.05
                strength = min(strength, 0.7)
            return strength

        name, score, _ = HandEvaluator.evaluate(hole, comm)
        base = {
            "High Card": 0.15, "One Pair": 0.35, "Two Pair": 0.55,
            "Three of a Kind": 0.70, "Straight": 0.80, "Flush": 0.85,
            "Full House": 0.92, "Four of a Kind": 0.97,
            "Straight Flush": 0.99, "Royal Flush": 1.0,
        }
        s = base.get(name, 0.2)
        s += random.uniform(-0.05, 0.05)
        return max(0.0, min(1.0, s))

    def _ai_action(self, player):
        to_call = self.current_bet - player.bet
        strength = self._ai_hand_strength(player)
        r = random.random()

        if to_call == 0:
            if strength >= 0.7 and r < 0.5 and player.chips > self.BIG_BLIND:
                bet_amt = min(player.chips, max(self.BIG_BLIND, int(self.pot * (0.3 + random.random() * 0.5))))
                placed = player.place_bet(bet_amt)
                self.pot += placed
                self.current_bet = player.bet
                player.has_acted = True
                self._mark_others_unacted(player)
                self._add_log(f"{player.name} bets {placed}." + (" (all-in!)" if player.all_in else ""))
            else:
                player.has_acted = True
                self._add_log(f"{player.name} checks.")
        else:
            pot_odds = to_call / (self.pot + to_call) if (self.pot + to_call) > 0 else 1

            if strength >= 0.8 and r < 0.35 and player.chips > to_call + 20:
                raise_to = self.current_bet + min(player.chips - to_call, max(self.BIG_BLIND, int(self.pot * (0.4 + random.random() * 0.6))))
                additional = raise_to - player.bet
                placed = player.place_bet(additional)
                self.pot += placed
                self.current_bet = player.bet
                player.has_acted = True
                self._mark_others_unacted(player)
                self._add_log(f"{player.name} raises to {player.bet}." + (" (all-in!)" if player.all_in else ""))
            elif strength >= pot_odds or (strength >= 0.4 and r < 0.5):
                placed = player.place_bet(to_call)
                self.pot += placed
                player.has_acted = True
                self._add_log(f"{player.name} calls {placed}." + (" (all-in!)" if player.all_in else ""))
            else:
                player.folded = True
                player.has_acted = True
                self._add_log(f"{player.name} folds.")

    def _build_side_pots(self):
        """Split self.pot into layers by contribution level, so an all-in player
        for less than others never gets a claim on chips beyond what they matched.

        Each layer's amount is owned only by players who contributed at least
        that level; a layer is only *winnable* by non-folded players among
        those contributors (folded players' money still counts toward the
        layer's size — it just has no claim on it). Layers with no eligible
        (non-folded) contributor can't happen with normal betting, but if it
        ever did, that amount rolls forward into the next layer so no chips
        are ever lost.
        """
        contributions = [(p, p.total_bet_this_hand) for p in self.players if p.total_bet_this_hand > 0]
        if not contributions:
            return []

        levels = sorted(set(c for _, c in contributions))
        pots = []
        prev = 0
        carry = 0
        for level in levels:
            contributors_at_level = [p for p, c in contributions if c >= level]
            amount = (level - prev) * len(contributors_at_level) + carry
            eligible = [p for p in contributors_at_level if not p.folded]
            if eligible and amount > 0:
                pots.append({"amount": amount, "eligible": eligible})
                carry = 0
            else:
                carry = amount
            prev = level

        if carry:
            if pots:
                pots[-1]["amount"] += carry
            else:
                pots.append({"amount": carry, "eligible": [p for p in self.players if not p.folded]})
        return pots

    def _end_hand(self):
        """Resolve the hand — showdown or win by fold."""
        non_folded = [p for p in self.players if not p.folded]

        if len(non_folded) == 1:
            winner = non_folded[0]
            winner.chips += self.pot
            self.winners = [winner]
            self._add_log(f"{winner.name} wins {self.pot} acorns (everyone else folded).")
            self.pot = 0
        else:
            # Showdown
            self._add_log("─── Showdown ───")
            self.showdown_info = []
            evals = {}
            for p in non_folded:
                name, score, five = HandEvaluator.evaluate(p.hole_cards, self.community)
                evals[p] = (name, score, five)
                self.showdown_info.append({
                    "player": p.name, "hole": [c.to_dict() for c in p.hole_cards],
                    "hand_name": name, "best_five": [c.to_dict() for c in five] if five else [],
                })

            # Award each pot layer separately so an all-in short stack can
            # only win up to what they matched; any excess above that goes
            # into a side pot contested only by players who covered it.
            payouts = {}  # player -> (total amount, hand name used to win it)
            for pot in self._build_side_pots():
                eligible = pot["eligible"]
                if not eligible:
                    continue
                best_score = max(evals[p][1] for p in eligible)
                pot_winners = [p for p in eligible if evals[p][1] == best_score]
                share, remainder = divmod(pot["amount"], len(pot_winners))
                for i, w in enumerate(pot_winners):
                    amt = share + (1 if i < remainder else 0)
                    w.chips += amt
                    prev_amt, _ = payouts.get(w, (0, None))
                    payouts[w] = (prev_amt + amt, evals[w][0])

            self.winners = list(payouts.keys())
            for w, (amt, hand_name) in payouts.items():
                self._add_log(f"{w.name} wins {amt} acorns with {hand_name}!")
            self.pot = 0

        self.phase = "showdown"
        self._needs_action = False
        self.current_player_idx = None

        # Check for game over
        active = [p for p in self.players if p.chips > 0]
        if len(active) <= 1 or self.players[0].chips <= 0:
            self.phase = "game_over"

    def get_state(self):
        """Return full game state for the frontend."""
        you = self.players[0]

        # Determine which cards to show for each player
        players_info = []
        for i, p in enumerate(self.players):
            reveal = (p.is_human or
                      (self.phase == "showdown" and not p.folded) or
                      self.phase == "game_over")

            info = {
                "name": p.name,
                "is_human": p.is_human,
                "chips": p.chips,
                "bet": p.bet,
                "total_bet": p.total_bet_this_hand,
                "folded": p.folded,
                "all_in": p.all_in,
                "is_dealer": i == self.dealer_pos,
                "is_current_turn": i == self.current_player_idx and self._needs_action,
                "hole_cards": self._cards_to_dict(p.hole_cards, reveal=reveal) if p.hole_cards else [],
            }
            players_info.append(info)

        # Determine valid actions for the human player
        valid_actions = []
        if self._needs_action and self.current_player_idx is not None:
            p = self.players[self.current_player_idx]
            if p.is_human:
                to_call = self.current_bet - p.bet
                if to_call == 0:
                    valid_actions.append({"action": "check", "label": "Check"})
                    if p.chips > 0:
                        valid_actions.append({"action": "bet", "label": "Bet", "min": self.BIG_BLIND, "max": p.chips})
                else:
                    valid_actions.append({"action": "call", "label": f"Call {to_call}", "amount": to_call})
                    if p.chips > to_call:
                        valid_actions.append({"action": "raise", "label": "Raise", "min": self.current_bet + self.BIG_BLIND, "max": p.bet + p.chips})
                valid_actions.append({"action": "fold", "label": "Fold"})

        return {
            "phase": self.phase,
            "round_num": self.round_num,
            "pot": self.pot,
            "current_bet": self.current_bet,
            "community_cards": [c.to_dict() for c in self.community],
            "players": players_info,
            "valid_actions": valid_actions,
            "log": self.log[-30:],
            "winners": [w.name for w in self.winners],
            "showdown_info": self.showdown_info,
            "can_start_new_hand": self.phase in ("showdown", "waiting") and self.players[0].chips > 0,
            "dealer_pos": self.dealer_pos,
            "current_player_idx": self.current_player_idx,
            "small_blind": self.SMALL_BLIND,
            "big_blind": self.BIG_BLIND,
        }
