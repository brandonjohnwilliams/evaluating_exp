from otree.api import *
import random
import json

doc = """
Second-order evaluation: participants predict which profile the other group
most often chose in Part 1. Groups rotate according to the group_rotation
list stored in session.vars by Part 1. 
"""


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

class C(BaseConstants):
    NAME_IN_URL = 'second_order_vote'
    PLAYERS_PER_GROUP = None   # flexible groups, designed to cover all groups from original
    NUM_ROUNDS = 25            # mirrors original: 24 synthetic pairs + 1 real pair


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):

    # Core choice
    selected_transcript = models.IntegerField() # this is imputed now rather than choice

    # Derived from choice (populated in before_next_page)
    chosen_gender = models.StringField()
    chosen_name = models.StringField()
    chosen_gpa = models.FloatField()
    choice_type = models.StringField()  # real or synthetic
    chosen_display_position = models.StringField()  # was the chosen profile displayed first or second
    chosen_profile_index = models.StringField()  # was it profile_1 or profile_2 from JSON

    # voting information stored

    # store votes based on original pair ordering in JSON
    profile_1_votes = models.IntegerField()
    profile_2_votes = models.IntegerField()

    # store votes based on display order
    votes_1 = models.IntegerField()
    votes_2 = models.IntegerField()

    # identifies which grade pair from the original list we are evaluating
    pair_id = models.IntegerField()

    # Group metadata
    json_group = models.StringField()

    # shows which group we are evaluating from part 1, this is fixed according to the rotational structure
    target_group = models.StringField()

    # how many votes matched the actual assignment
    votes_correct = models.IntegerField()

    # Displayed profiles
    name_1 = models.StringField()
    gender_1 = models.StringField()
    gpa_1 = models.FloatField()

    name_2 = models.StringField()
    gender_2 = models.StringField()
    gpa_2 = models.FloatField()

    grade_1_1 = models.StringField()
    grade_1_2 = models.StringField()
    grade_1_3 = models.StringField()
    grade_1_4 = models.StringField()

    grade_2_1 = models.StringField()
    grade_2_2 = models.StringField()
    grade_2_3 = models.StringField()
    grade_2_4 = models.StringField()

    # store the real original votes
    votes_1_correct = models.IntegerField()
    votes_2_correct = models.IntegerField()

    # subsample votes (at individual level)
    votes_1_sampled = models.IntegerField()
    votes_2_sampled = models.IntegerField()

    # Store if it was displayed as in the original pairs or reverse
    displayed_order = models.StringField()

    # Comprehension check variable
    comprehension_q1 = models.StringField(
        label="1. What are you asked to do in the Evaluation Task?",
        choices=[
            ['A', 'Identify which student profile is real'],
            ['B', 'Pick the lowest performing student'],
            ['C', 'Guess how many of the three previous participants chose each student profile as getting the larger '
                  'number of correct answers on a multiple-choice economics quiz'],
            ['D', 'Guess which student got the larger number of correct answers on a multiple-choice economics quiz'],
        ],
        widget=widgets.RadioSelect,
        blank=False,
    )
    comprehension_q1_attempts = models.IntegerField(initial=1)

# ---------------------------------------------------------------------------
# Helper: populate chosen_* fields after a choice is submitted
# ---------------------------------------------------------------------------

def set_chosen_vars(player):
    # store the profile information on the chosen profile
    # player chose the left hand side option
    print(player.votes_1, player.votes_2)
    if player.votes_1 > player.votes_2:
        player.selected_transcript = 1
    elif player.votes_1 < player.votes_2:
        player.selected_transcript = 2
    else:
        print("Error: no vote winner")


    if player.selected_transcript == 1:
        player.chosen_gender = player.gender_1
        player.chosen_name = player.name_1
        player.chosen_gpa = player.gpa_1

        # note that this was first position
        player.chosen_display_position = "first"

        # store this as the location in the original JSON (for most pairs, left is min-blemish choice)
        if player.displayed_order == "profile_1,profile_2":
            player.chosen_profile_index = "profile_1"
            # assign votes back to original pair order
            player.profile_1_votes = player.votes_1
            player.profile_2_votes = player.votes_2
        elif player.displayed_order == "profile_2,profile_1":
            player.chosen_profile_index = "profile_2"
            # assign votes back to original pair order
            player.profile_2_votes = player.votes_1
            player.profile_1_votes = player.votes_2
        else:
            print("Unable to parse display order")

    # player chose the right hand side option
    elif player.selected_transcript == 2:
        player.chosen_gender = player.gender_2
        player.chosen_name = player.name_2
        player.chosen_gpa = player.gpa_2
        player.chosen_display_position = "second"

        # store this as the location in the original JSON (for most pairs, left is excellence choice)
        if player.displayed_order == "profile_1,profile_2":
            player.chosen_profile_index = "profile_2"
            # assign votes back to original pair order
            player.profile_1_votes = player.votes_1
            player.profile_2_votes = player.votes_2
        elif player.displayed_order == "profile_2,profile_1":
            player.chosen_profile_index = "profile_1"
            # assign votes back to original pair order
            player.profile_2_votes = player.votes_1
            player.profile_1_votes = player.votes_2
        else:
            print("Unable to parse display order")

    # store and evaluate special values for real pair
    if player.pair_id == 25:
        player.choice_type = "real pair"

    else:
        player.choice_type = "synthetic pair"

# ---------------------------------------------------------------------------
# Helpers: establishing group sizes
# ---------------------------------------------------------------------------
def get_group_sizes(n):
    # Returns a list of group sizes for a given number of participants, based on the fixed session-size table
    sub_group = {
        15: [3, 3, 4, 5],
        16: [3, 3, 5, 5],
        17: [3, 4, 5, 5],
        18: [3, 3, 3, 3, 3, 3],
        19: [3, 3, 3, 3, 3, 4],
        20: [3, 3, 3, 3, 3, 5],
        21: [3, 3, 3, 3, 4, 5],
        22: [3, 3, 3, 3, 5, 5],
        23: [3, 3, 3, 4, 5, 5],
        24: [3, 3, 3, 3, 3, 3, 3, 3],
        25: [3, 3, 3, 3, 3, 3, 3, 4],
        26: [3, 3, 3, 3, 3, 3, 3, 5],
    }

    if n not in sub_group:
        raise ValueError(
            f"No group configuration defined for {n} participants."
        )

    return sub_group[n]


def make_subgroup_matrix(players):
    random.shuffle(players)

    # should be value between 3 and 5
    sizes = get_group_sizes(len(players))

    # create the player matrix
    matrix, start = [], 0

    # loop through all groups and assign players, then return for saving
    for size in sizes:
        matrix.append(players[start:start + size])
        start += size
    return matrix

# ---------------------------------------------------------------------------
# Session setup
# ---------------------------------------------------------------------------

def creating_session(subsession):
    if subsession.round_number == 1:
        players = subsession.get_players()
        matrix = make_subgroup_matrix(players)
        subsession.set_group_matrix(matrix)
        # debug
        print("Group matrix assignments: ", subsession.session.num_participants , " players assigned to ", len(subsession.get_groups()),
              " groups with structure ", subsession.get_groups(),)

        # check which group to start with (this must be entered manually)
        starting_group = int(subsession.session.config.get('starting_group'))

        # save for reference for the next session (-1 for JSON index)
        last_group = starting_group + len(subsession.get_groups()) - 1
        subsession.session.vars['last_group_assigned'] = last_group

    else:
        subsession.group_like_round(1)

    with open('comparisons.json', 'r', encoding='utf-8') as f:
        data = json.load(f)

    for group in subsession.get_groups():
        starting_group = int(subsession.session.config.get('starting_group'))

        # group index is the group number in session (min 1 max 8) - 1 (to match JSON index) + previous groups
        # so e.g. group 3 in session 2 (where session 1 had 6 group) is indexed to 3 - 1 + 6 = 8
        group_idx = int(group.id_in_subsession) - 1 + starting_group

        shared_sequence = data[str(group_idx)]

        for player in group.get_players():
            if subsession.round_number == 1:
                # save these to participant variables, although they are vestigial from experiment 1
                player.participant.vars['p1_shared_sequence'] = shared_sequence
                player.participant.vars['p1_json_group'] = str(group_idx)
                player.participant.vars['subgroup_id'] = group.id_in_subsession

                # Participant-specific randomised order of comparisons
                order = list(range(len(shared_sequence)))
                random.shuffle(order)
                player.participant.vars['p1_pair_sequence'] = order

                # Participant-specific display order within each pair
                profile_order_sequence = [
                    ('profile_1', 'profile_2') if random.choice([True, False])
                    else ('profile_2', 'profile_1')
                    for _ in order
                ]
                player.participant.vars['p1_profile_order_sequence'] = profile_order_sequence

            sequence = player.participant.vars['p1_shared_sequence']
            pair_index = player.participant.vars['p1_pair_sequence'][player.round_number - 1]
            pair = sequence[pair_index]
            first_key, second_key = player.participant.vars['p1_profile_order_sequence'][player.round_number - 1]

            first_profile = pair[first_key]
            second_profile = pair[second_key]

            player.json_group = player.participant.vars['p1_json_group']
            player.pair_id = pair['pair_id']

            # store all the variables
            player.name_1 = first_profile['name']
            player.gender_1 = first_profile['gender']
            player.gpa_1 = first_profile['gpa']
            player.votes_1_correct = first_profile['votes']

            player.name_2 = second_profile['name']
            player.gender_2 = second_profile['gender']
            player.gpa_2 = second_profile['gpa']
            player.votes_2_correct = second_profile['votes']

            # store subsampled votes (done at the individual level)
            v1, v2 = player.votes_1_correct, player.votes_2_correct

            if v1 + v2 > 3:
                pool = [1] * v1 + [2] * v2  # one entry per individual vote
                draw = random.sample(pool, 3)  # 3 votes, without replacement
                player.votes_1_sampled = draw.count(1)
                player.votes_2_sampled = draw.count(2)
            else:
                player.votes_1_sampled = v1
                player.votes_2_sampled = v2


            player.grade_1_1, player.grade_1_2, player.grade_1_3, player.grade_1_4 = first_profile['grades']
            player.grade_2_1, player.grade_2_2, player.grade_2_3, player.grade_2_4 = second_profile['grades']

            player.displayed_order = f"{first_key},{second_key}"

# ---------------------------------------------------------------------------
# Payoffs
# ---------------------------------------------------------------------------
def set_payoffs(player):
    if player.votes_correct == 3:
        player.payoff = 1
    else:
        player.payoff = 0

# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

class Welcome(Page):
    @staticmethod
    def is_displayed(player):
        return player.round_number == 1


class Instructions(Page):
    @staticmethod
    def is_displayed(player):
        return player.round_number == 1

    @staticmethod
    def vars_for_template(player):
        return dict(
            pay_correct=player.session.config['pay_correct'],
            test=1 if player.session.config.get('test') else 0,
        )


class ComprehensionCheck(Page):
    form_model = 'player'
    form_fields = ['comprehension_q1']

    @staticmethod
    def is_displayed(player):
        return player.round_number == 1

    def vars_for_template(player):
        choices1 = [
            ['A', 'Identify which student profile is real'],
            ['B', 'Pick the lowest performing student'],
            ['C', 'Guess how many of the three previous participants chose each student profile as getting the larger '
                  'number of correct answers on a multiple-choice economics quiz'],
            ['D', 'Guess which student got the larger number of correct answers on a multiple-choice economics quiz'],
        ]

        # Shuffle once and persist the order
        if 'comprehension_q1_order' not in player.participant.vars:
            random.shuffle(choices1)
            player.participant.vars['comprehension_q1_order'] = choices1
        else:
            choices1 = player.participant.vars['comprehension_q1_order']

        selected1 = player.field_maybe_none('comprehension_q1')
        return dict(
            choices1=choices1,
            selected1=selected1,
        )

    def error_message(player, values):
        if values['comprehension_q1'] != 'C':
            player.comprehension_q1_attempts += 1
            return 'Your answer is incorrect, please try again.'

    def before_next_page(player, timeout_happened):
        if player.comprehension_q1_attempts < 2:
            player.participant.comprehension1pay = 1
        else:
            player.participant.comprehension1pay = 0


class Begin(Page):
    @staticmethod
    def is_displayed(player):
        return player.round_number == 1


class Evaluation(Page):
    form_model = 'player'
    form_fields = ['votes_1', 'votes_2']
    timeout_seconds = 120

    @staticmethod
    def vars_for_template(player):
        total_votes = player.votes_1_sampled + player.votes_2_sampled
        return dict(
            name1=player.name_1,
            name2=player.name_2,
            gpa1=player.gpa_1,
            gpa2=player.gpa_2,
            gpa1grade1=player.grade_1_1,
            gpa1grade2=player.grade_1_2,
            gpa1grade3=player.grade_1_3,
            gpa1grade4=player.grade_1_4,
            gpa2grade1=player.grade_2_1,
            gpa2grade2=player.grade_2_2,
            gpa2grade3=player.grade_2_3,
            gpa2grade4=player.grade_2_4,
            total_votes=total_votes,
        )

    @staticmethod
    def js_vars(player):
        return dict(test=1 if player.session.config.get('test') else 0)


    @staticmethod
    def error_message(player, values):
        if values['votes_1'] + values['votes_2'] != player.votes_1_sampled + player.votes_2_sampled:
            return 'Your votes must add up to the total number of evaluators.'

    @staticmethod
    def before_next_page(player, timeout_happened):
        if timeout_happened or player.field_maybe_none('votes_1') is None:
            player.votes_correct = 0
            return

        set_chosen_vars(player)

        player.votes_correct = (
                min(player.votes_1, player.votes_1_sampled)
                + min(player.votes_2, player.votes_2_sampled)
        )

        set_payoffs(player)

        if 'p2_correct' not in player.participant.vars:
            player.participant.vars['p2_correct'] = 0

        if player.votes_correct == 3:
            player.participant.vars['p2_correct'] += 1





page_sequence = [
    Welcome,
    Instructions,
    ComprehensionCheck,
    Begin,
    Evaluation,
]