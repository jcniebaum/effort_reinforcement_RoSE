from .general_utils import (
    show_instructions, win_stim, win_gui, DEBUG_CONFIG
)

def show_opening_screen(image_paths):
    show_instructions(
        text="WELCOME TO SPACE! \n\nYou are a space explorer traveling through space! While you are exploring, you will have different kinds of missions to complete.\n\nYou can press the spacebar to keep going through the instructions.",
        background_image=image_paths['standard_background']
    ) 


def show_direction_instructions(inhib_config, image_paths):
    # Show Direction instructions 1 
    show_instructions(
        text=f"One mission is the {inhib_config.direction_text} mission.\n\nThe {inhib_config.direction_text} looks like this:",
        central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080),
        background_image=image_paths['standard_background']
    )

    # Show Direction instructions 2
    show_instructions(
        text=f"During the {inhib_config.direction_text} mission, you will see different colored atoms moving across the screen. The atoms look just like the picture below.\n\nTo help the {inhib_config.direction_text}, your mission will be to judge which DIRECTION most of the atoms are moving: Left or Right.",
        background_image=image_paths['standard_background'],
        central_image=image_paths['dot_example'], central_size=(500/1080, 500/1080),
        left_image=inhib_config.direction_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.direction_task_image, right_size=(225/1080, 225/1080)
    )

    # Show Direction instructions 3
    show_instructions(
        text="If most of the atoms are moving LEFT, press the F key.\n\nIf most of the atoms are moving RIGHT, press the J key.",
        background_image=image_paths['standard_background'],
        central_image=image_paths['dot_example'], central_size=(500/1080, 500/1080),
        left_image=inhib_config.direction_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.direction_task_image, right_size=(225/1080, 225/1080)
    )

    # Show Direction instructions 4 
    show_instructions(
        text="At the bottom of the screen, you can see reminders for which key to press. The arrows and colors will stay the same for all of the missions.",
        background_image=image_paths['standard_background'],
        left_image=image_paths['left_key_inhibition'], left_size=(180/1080, 160/1080), left_pos=(-425/1080, -400/1080),
        right_image=image_paths['right_key_inhibition'], right_size=(180/1080, 160/1080), right_pos=(425/1080, -400/1080)
    )

    # Show Direction instructions 5
    show_instructions(
        text=f"Let's practice playing the {inhib_config.direction_text} mission.\n\nTry to respond as quickly and as accurately as you can. You need to get most of the missions right to move on.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
    )


def show_color_instructions(inhib_config, image_paths):
        
    # Show Color instructions 1
    show_instructions(
        text=f"One mission is the {inhib_config.color_text} mission.\n\nThe {inhib_config.color_text} looks like this:",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
    )

    # Show Color instructions 2
    show_instructions(
        text=f"In the {inhib_config.color_text} mission, you will see different colored atoms moving across the screen.\n\nFor the {inhib_config.color_text} mission, you need to judge what COLOR most of the atoms are.",
        background_image=image_paths['standard_background'],
        central_image=image_paths['dot_example'], central_size=(500/1080, 500/1080),
        left_image=inhib_config.color_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.color_task_image, right_size=(225/1080, 225/1080)
    )

    # Show Color instructions 3
    show_instructions(
        text="At the bottom of the screen, you can see reminders for which key to press for each color.\n\nIf most of the atoms are YELLOW or PURPLE,\npress the F key.\n\n If most of the atoms are BLUE or ORANGE,\npress the J key.",
        background_image=image_paths['standard_background'],
        central_image=image_paths['dot_example'], central_size=(500/1080, 500/1080),
        left_image=image_paths['left_key_inhibition'], left_size=(180/1080, 160/1080), left_pos=(-400/1080, -400/1080),
        right_image=image_paths['right_key_inhibition'], right_size=(180/1080, 160/1080), right_pos=(400/1080, -400/1080)
    )

    # Show Color instructions 4
    show_instructions(
        text="Because most of the atoms are BLUE on this screen, you should press the J key.",
        background_image=image_paths['standard_background'],
        central_image=image_paths['dot_example'], central_size=(500/1080, 500/1080),
        left_image=image_paths['left_key_inhibition'], left_size=(180/1080, 160/1080), left_pos=(-400/1080, -400/1080),
        right_image=image_paths['right_key_inhibition'], right_size=(180/1080, 160/1080), right_pos=(400/1080, -400/1080)
    )

    # Show Color instructions 5
    show_instructions(
        text=f"Let's practice playing the {inhib_config.color_text} mission.\n\nTry to respond as quickly and as accurately as you can. You need to get most of the missions right to move on.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080),
    )

def show_forced_motion_choice_instructions(inhib_config, image_paths): 
        # Show  Forced Motion Choice Instruction 1
        show_instructions(
            text=f"Later, you will get to pick for yourself which missions you would like to complete.\n\nFirst, practice picking the {inhib_config.direction_text} mission.\n\nFor the next part, pick the {inhib_config.direction_text} mission every single time.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
        )

        # Show Motion Forced Choice Instruction 2
        show_instructions(
            text=f"You will see both missions on the left and right side of the screen.\n\nPay attention to which side the {inhib_config.direction_text} mission is on to make sure you pick the correct mission.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080),
        )

        # Show Motion Forced Choice Instruction 3
        show_instructions(
            text=f"To pick the mission on the left, press the F key.\n\nTo pick the mission on the right, press the J key. \n\nIf the {inhib_config.direction_text} is on the left, press the F key. If the {inhib_config.direction_text} is on the right, press the J key.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
        )

        # Show Motion Forced Choice Instruction 4
        show_instructions(
            text=f"Remember, each time you pick the {inhib_config.direction_text} mission, you need to judge which DIRECTION most of the atoms are moving on the screen.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
        )


def show_forced_color_choice_instructions(inhib_config, image_paths): 
        # Show Color Forced Choice Instruction 1
        show_instructions(
            text=f"Later, you will get to pick for yourself which missions you would like to complete. First, practice picking the {inhib_config.color_text} mission.\n\nFor the next part, pick the {inhib_config.color_text} mission every single time.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
        )

        # Show Motion Forced Choice Instruction 2
        show_instructions(
            text=f"You will see both missions on the left and right side of the screen.\n\nPay attention to which side the {inhib_config.color_text} mission is on to make sure you pick the correct mission.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
        )

        # Show Motion Forced Choice Instruction 3
        show_instructions(
            text=f"To pick the mission on the left, press the F key.\n\nTo pick the mission on the right, press the J key.\n\nIf the {inhib_config.color_text} is on the left, press the F key. If the {inhib_config.color_text} is on the right, press the J key.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
        )

        # Show Motion Forced Choice Instruction 4
        show_instructions(
            text=f"Remember, each time you complete the {inhib_config.color_text} mission, you need to judge which COLOR most of the atoms are on the screen.",
            background_image=image_paths['standard_background'],
            central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
        )
        
        
def show_forced_motion_choice_instructions_2(inhib_config, image_paths):
    # Show  Forced Motion Choice Instruction 1

    show_instructions(
        text=f"Now, practice picking the {inhib_config.direction_text} mission.\n\nFor the next part, pick the {inhib_config.direction_text} mission every single time.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
    )

    # Show Motion Forced Choice Instruction 2
    show_instructions(
        text=f"You will see both missions to pick from on the left and right side of the screen.\n\nTo pick the mission on the left, press the F key.\n\nTo pick the mission on the right, press the J key.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
    )

    # Show Motion Forced Choice Instruction 3
    show_instructions(
        text=f"Pay attention to which side the {inhib_config.direction_text} mission is on to make sure you pick the correct mission.\n\nIf the {inhib_config.direction_text} is on the left, press the F key. If the {inhib_config.direction_text} is on the right, press the J key.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
    )

    # Show Motion Forced Choice Instruction 4
    show_instructions(
        text=f"Remember, each time you pick the {inhib_config.direction_text} mission, you need to judge which DIRECTION most of the atoms are moving on the screen.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.direction_task_image, central_size=(225/1080, 225/1080)
    )

def show_forced_color_choice_instructions_2(inhib_config, image_paths):
    # Show Color Forced Choice Instruction 1 — "Now, practice picking..." (second forced block)
    show_instructions(
        text=f"Now, practice picking the {inhib_config.color_text} mission.\n\nFor the next part, pick the {inhib_config.color_text} mission every single time.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
    )

    # Show Color Forced Choice Instruction 2
    show_instructions(
        text=f"You will see both missions to pick from on the left and right side of the screen.\n\nTo pick the mission on the left, press the F key.\n\nTo pick the mission on the right, press the J key.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
    )

    # Show Color Forced Choice Instruction 3
    show_instructions(
        text=f"Pay attention to which side the {inhib_config.color_text} mission is on to make sure you pick the correct mission.\n\nIf the {inhib_config.color_text} is on the left, press the F key. If the {inhib_config.color_text} is on the right, press the J key.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
    )

    # Show Color Forced Choice Instruction 4
    show_instructions(
        text=f"Remember, each time you complete the {inhib_config.color_text} mission, you need to judge which COLOR most of the atoms are on the screen.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image, central_size=(225/1080, 225/1080)
    )


def show_baseline_free_choice_instructions(inhib_config, image_paths):
    # Show Baseline Choice Instruction 1
    show_instructions(
        text=f"Great! For the next part, you get to pick which missions you want to complete.\n\nYou can pick each mission as many times or as few times as you want. It's up to you which missions you want to complete.",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.direction_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.color_task_image, right_size=(225/1080, 225/1080)
    )

    # Show Baseline Choice Instruction 2
    show_instructions(
        text=f"If you begin to like one mission more than the other, you can pick that mission more often or even all of the time. It's up to you!",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.direction_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.color_task_image, right_size=(225/1080, 225/1080)
    )

def show_TS_mission_intro(switch_config, image_paths):
    """Introduce the two switch-task missions (Booster Ray / Space Station).
    Called as its own step (10B0) before the practice steps begin."""

    # Introduction Instructions 1
    show_instructions(
        text=f"For the next part, you are going to play two more kinds of missions: the {switch_config.low_text} mission and the {switch_config.high_text} mission.\n\nThe missions look like this:",
        background_image=image_paths['standard_background'],
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )

    # Introduction Instructions 2
    show_instructions(
        text=f"For both the {switch_config.low_text} mission and the {switch_config.high_text} mission, you will need to sort pictures of blue and orange planets and rockets by their COLOR or by their SHAPE. The pictures look like this:",
        background_image=image_paths['standard_background'],
        left_image=image_paths['orange_stims'], left_size=(400/1080, 400/1080), left_pos=(-200/1080, 0),
        right_image=image_paths['blue_stims'], right_size=(400/1080, 400/1080), right_pos=(200/1080, 0)
    )


def show_TS_intro_practice_instructions(image_paths):
    """Color-sorting practice instructions (step 10B1). Mission intro is now in show_TS_mission_intro."""

    # Color Practice Instructions 1
    show_instructions(
        text=f"First, let's practice sorting the pictures by their COLOR.",
        background_image=None,
        central_image=image_paths['color_rule_cue'], central_size=(350/1080, 350/1080),
        left_image=image_paths['left_key_switch'], left_size=(150/1080, 150/1080), left_pos=(-500/1080, -400/1080),
        right_image=image_paths['right_key_switch'], right_size=(85/1080, 150/1080), right_pos=(500/1080, -400/1080)
    )

    # Color Practice Instructions 2
    show_instructions(
        text=f"When you see a circle of color splotches around the pictures like this, then you need to sort by COLOR.\n\nIf the picture is orange, you need to press the J key.\n\nIf the picture is blue, you need to press the F key.",
        background_image=None,
        central_image=image_paths['color_rule_cue'], central_size=(350/1080, 350/1080),
        left_image=image_paths['left_key_switch'], left_size=(150/1080, 150/1080), left_pos=(-500/1080, -400/1080),
        right_image=image_paths['right_key_switch'], right_size=(85/1080, 150/1080), right_pos=(500/1080, -400/1080)
    )

    # Color Practice Instructions 3
    show_instructions(
        text="Try to sort as fast as you can, but you need to sort most of the pictures correctly to move on.",
        background_image=None,
        central_image=image_paths['color_rule_cue'],  central_size=(350/1080, 350/1080),
        left_image=image_paths['left_key_switch'], left_size=(150/1080, 150/1080), left_pos=(-500/1080, -400/1080),
        right_image=image_paths['right_key_switch'], right_size=(85/1080, 150/1080), right_pos=(500/1080, -400/1080)
    )


def show_TS_shape_practice_instructions(image_paths):

    # Shape Practice Instructions 1
    show_instructions(
        text=f"Great! Now, let's practice sorting the pictures by their SHAPE. When you see a circle of shapes around the picture like this, that means you need to sort by shape.",
        background_image=None,
        central_image=image_paths['shape_rule_cue'], central_size=(350/1080, 350/1080),
        left_image=image_paths['left_key_switch'], left_size=(150/1080, 150/1080), left_pos=(-500/1080, -400/1080),
        right_image=image_paths['right_key_switch'], right_size=(85/1080, 150/1080), right_pos=(500/1080, -400/1080)
    )

    # Shape Practice Instructions 2
    show_instructions(
        text=f"If the picture is a planet, you need to press the F key.\n\nIf the picture is a rocket, you need to press the J key.",
        background_image=None,
        central_image=image_paths['shape_rule_cue'], central_size=(350/1080, 350/1080),
        left_image=image_paths['left_key_switch'], left_size=(150/1080, 150/1080), left_pos=(-500/1080, -400/1080),
        right_image=image_paths['right_key_switch'], right_size=(85/1080, 150/1080), right_pos=(500/1080, -400/1080)
    )

    # Shape Practice Instructions 3
    show_instructions(
        text="Try to go as fast as you can, but you need to sort most of the pictures correctly to move on.",
        background_image=None,
        central_image=image_paths['shape_rule_cue'],  central_size=(350/1080, 350/1080),
        left_image=image_paths['left_key_switch'], left_size=(150/1080, 150/1080), left_pos=(-500/1080, -400/1080),
        right_image=image_paths['right_key_switch'], right_size=(85/1080, 150/1080), right_pos=(500/1080, -400/1080)
    )


def show_TS_mixed_practice_instructions_1(image_paths):
    show_instructions(
        text="Now, practice sorting the pictures by color AND by shape. Look carefully at the circle around the pictures to know which sorting rule you need to follow.",
        background_image=None,
        left_image=image_paths['color_rule_cue'], left_size=(350/1080, 350/1080), left_pos=(-250/1080, 0),
        right_image=image_paths['shape_rule_cue'], right_size=(350/1080, 350/1080), right_pos=(250/1080, 0)
    )

    # Mixed Practice Instructions 2
    show_instructions(
        text="When you see the circle of shapes, you need to sort by rockets and planets.\n\nWhen you see the circle of color splotches, you need to sort by orange and blue.",
        background_image=None,
        left_image=image_paths['color_rule_cue'], left_size=(350/1080, 350/1080), left_pos=(-250/1080, 0),
        right_image=image_paths['shape_rule_cue'], right_size=(350/1080, 350/1080), right_pos=(250/1080, 0)
    )

    # Mixed Practice Instructions 3
    show_instructions(
        text="Try to go as fast as you can, but you need to sort most of the pictures right to move on.",
        background_image=None,
        left_image=image_paths['color_rule_cue'], left_size=(350/1080, 350/1080), left_pos=(-250/1080, 0),
        right_image=image_paths['shape_rule_cue'], right_size=(350/1080, 350/1080), right_pos=(250/1080, 0)
    )


def show_TS_mixed_practice_instructions_2(switch_config, image_paths): 
    # Mixed Practice Instructions 3
    show_instructions(
        text=f"Great! Now you're ready to start completing the {switch_config.low_text} mission and the {switch_config.high_text} mission.",
        background_image=image_paths['standard_background'],
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )

    # Mixed Practice Instructions 3
    show_instructions(
        text=f"Just like before, the {switch_config.low_text} mission and the {switch_config.high_text} mission will be on the left and right sides of the screen.",
        background_image=image_paths['standard_background'],
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )

def show_low_familiarization_instruction_1(switch_config, image_paths):
    show_instructions(
        text=f"For the next part, you'll be doing the {switch_config.low_text} mission the entire time. All of the pictures you sort will be for the {switch_config.low_text} mission.",
        background_image=image_paths['standard_background'],
        central_image=switch_config.low_image, central_size=(300/1080, 300/1080)
    )
    show_instructions(
        text="Are you ready?",
        background_image=image_paths['standard_background']
        )

def show_high_familiarization_instruction_1(switch_config, image_paths): 
    show_instructions(
        text=f"For the next part, you'll be doing the {switch_config.high_text} mission the entire time. All of the pictures you sort will be from the {switch_config.high_text} mission.",
        background_image=image_paths['standard_background'],
        central_image=switch_config.high_image, central_size=(300/1080, 300/1080)
    )
    show_instructions(
        text="Are you ready?",
        background_image=image_paths['standard_background']
    )

def show_TS_free_choice_trial_instructions(switch_config, image_paths):
    show_instructions(
        text="Good job! Now, you get to choose which mission you want to complete.\n\nRemember, to choose the mission on the right, press the J key. To choose the mission on the left, press the F key.",
        background_image=image_paths['standard_background'],
        left_image=switch_config.left_image_cue, left_size=(300/1080, 300/1080), left_pos=(-200/1080, 0),
        right_image=switch_config.right_image_cue, right_size=(300/1080, 300/1080), right_pos=(200/1080, 0)
    )
    show_instructions(
        text="If you begin to like one mission more than the other, feel free to choose that mission more often or even all the time. It's up to you!",
        background_image=None,
        left_image=switch_config.left_image_cue, left_size=(300/1080, 300/1080), left_pos=(-200/1080, 0),
        right_image=switch_config.right_image_cue, right_size=(300/1080, 300/1080), right_pos=(200/1080, 0)
    )
    show_instructions(
        text="Are you ready?",
        background_image=None
    )


def show_break_screen(image_paths):
    show_instructions(
        text="Good job! Take a break.",
        background_image=image_paths['standard_background']
    )


def show_reward_training_instructions(inhib_config, image_paths): 
    
    show_instructions(
        text=f"For the next set of missions, you can earn space treasure!",
        background_image=image_paths['standard_background']
    )

    # Show Training Instructions 2
    show_instructions(
        text=f"If you see these aliens, they can deliver space treasure!",
        background_image=image_paths['reward_aliens']
    )

    # Show Training Instructions 3
    show_instructions(
        text=f"If you don't see any aliens, you can't earn any space treasure for that mission. The aliens aren't there.",
        background_image=image_paths['standard_background']
    )

    # Show Training Instructions 4
    show_instructions(
        text=f"Space treasure looks like this:",
        background_image=image_paths['space_treasure_example']
    )

    # Show Training Instructions 5
    show_instructions(
        text=f"For the upcoming missions, your goal is to get as much space treasure as you can. How much space treasure you get from the aliens depends on two things:\n\n WHICH MISSIONS YOU CHOOSE\n&\nHOW WELL YOU DO ON THE MISSIONS",
        background_image=image_paths['space_treasure_example']
    )

    # Show Training Instructions 6
    show_instructions(
        text=f"If you don't complete the mission correctly or if you are too slow to complete the mission, you won't receive any space treasure, even if you see aliens on the planet.\n\nIf you didn't get treasure, or if you didn't get very much treasure, you might have made a mistake or were too slow to respond.",
        background_image=image_paths['incorrect']
    )

    # Show Training Instructions 7
    show_instructions(
        text=f"Try to use how much space treasure you get from the aliens to help you decide which missions to complete and to improve how well you do on the missions.",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.direction_task_image,
        right_image=inhib_config.color_task_image
    )

    # Show Training Instructions 8
    show_instructions(
        text=f"Remember, in the {inhib_config.direction_text} mission, you judge which DIRECTION most of the atoms are moving on the screen.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.direction_task_image
    )

    # Show Training Instructions 9
    show_instructions(
        text=f"Remember, in the {inhib_config.color_text} mission, you judge which COLOR most of the atoms are on the screen.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image
    )

    # Show Training Instructions 10
    show_instructions(
        text=f"If you see these aliens before you pick which mission you want to complete, you can earn space treasure for that mission.",
        background_image=image_paths['reward_aliens']
    )

    # Show Training Instructions 11
    show_instructions(
        text=f"If you don't see any aliens before you pick which mission you want to complete, you can't earn any space treasure for that mission.",
        background_image=image_paths['standard_background']
    )

    # Show Training Instructions 12
    show_instructions(
        text=f"Are you ready?",
        background_image=image_paths['standard_background']
    )


def show_test_instructions(image_paths):
    # Show Test Instruction 1 
    show_instructions(
        text=f"All of the aliens have retreated. So, they won't be around to deliver any more space treasure for missions.",
        background_image=image_paths['standard_background']
    )

def show_TS_post_training_instructions(switch_config, image_paths): 

    # Free Choice Trial Instructions 1
    show_instructions(
        text=f"Good job! Now, you get to choose between completing the {switch_config.low_text} mission and the {switch_config.high_text} mission again.",
        background_image=None,
        left_image=switch_config.left_image_cue, left_size=(300/1080, 300/1080), left_pos=(-200/1080, 0),
        right_image=switch_config.right_image_cue, right_size=(300/1080, 300/1080), right_pos=(200/1080, 0)
    )

    # Free Choice Trial Instructions 2
    show_instructions(
        text="Remember, to choose the mission on the right, press the J key. To choose the mission on the left, press the F key.",
        background_image=None,
        left_image=switch_config.left_image_cue, left_size=(300/1080, 300/1080), left_pos=(-200/1080, 0),
        right_image=switch_config.right_image_cue, right_size=(300/1080, 300/1080), right_pos=(200/1080, 0)
    )

    # Free Choice Trial Instructions 3
    show_instructions(
        text="You can pick whichever missions you want to complete. If you like one mission more than the other, feel free to pick that one more often or even all the time.",
        background_image=None,
        left_image=switch_config.left_image_cue, left_size=(300/1080, 300/1080), left_pos=(-200/1080, 0),
        right_image=switch_config.right_image_cue, right_size=(300/1080, 300/1080), right_pos=(200/1080, 0)
    )

    # Show ready screen
    show_instructions(
        text="Are you ready?",
        background_image=image_paths['standard_background']
    )
    
    

def show_end_instructions(image_paths):
    show_instructions(
        text="Thank you for your participation!",
        background_image=image_paths['standard_background']
    )


def _pre_calibration_screen():
    show_instructions(
        text="Before we continue, we're going to calibrate the eye tracker.\n\nDo you have any questions?\n\nPress the spacebar when you're ready to calibrate.",
        background_image=None,
    )


def show_pre_calibration_prompt(ctx):
    """'Any questions?' screen before a section recalibration. Skipped in behavioral mode."""
    et = ctx.eyetracker
    if et is None or not et.eye_tracking_enabled:
        return
    _pre_calibration_screen()


def show_startup_calibration_prompt(calibrate_obj):
    """'Any questions?' screen before the initial startup calibration.

    Called before setup_eyetracking_system() so ctx doesn't exist yet.
    Skipped silently in behavioral/mouse mode.
    """
    if not getattr(calibrate_obj, 'eye_tracking_enabled', True):
        return
    _pre_calibration_screen()


# ================================================================== #
# Session 2 — specific instruction functions                          #
# ================================================================== #

def show_s2_opening_screen(image_paths):
    """Opening screens for Session 2 — 'welcome back' framing."""
    show_instructions(
        text="WELCOME BACK TO SPACE! \n\nYou are a space explorer! While you are exploring, you will have different kinds of missions to complete.\n\nYou can press the spacebar to keep going through the instructions.",
        background_image=image_paths['standard_background']
    )
    show_instructions(
        text="Today, you will be completing missions again. The missions are the same as you completed last time. \n\nLet's review the different kinds of missions.",
        background_image=image_paths['standard_background']
    )


def show_s2_baseline_free_choice_instructions(inhib_config, image_paths):
    """
    S2 baseline free-choice instructions (4 screens).

    S1 has 2 screens with slightly different wording; S2 adds a review of how
    to pick missions (which sides the ships are on, which key to press).
    """
    show_instructions(
        text=f"Now, you get to pick which missions you want to complete.\n\nLet's review how to pick the different missions.",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.left_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.right_task_image, right_size=(225/1080, 225/1080)
    )
    show_instructions(
        text="You will see both missions on the left and right side of the screen.\n\nPay attention to which side each mission is on.",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.left_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.right_task_image, right_size=(225/1080, 225/1080)
    )
    show_instructions(
        text="To pick the mission on the left, press the F key.\n\nTo pick the mission on the right, press the J key.",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.left_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.right_task_image, right_size=(225/1080, 225/1080)
    )
    show_instructions(
        text="If you begin to like one mission more than the other, you can pick that mission more often or even all of the time. It's up to you!",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.left_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.right_task_image, right_size=(225/1080, 225/1080)
    )


def show_s2_reward_training_instructions(inhib_config, image_paths):
    """
    S2 training instructions (9 screens — skips S1 screens 3 and 4).

    S1 screens 3 ('If you don't see any aliens...') and 4 ('Space treasure looks
    like this') are removed; screen 10 in S2 combines S1 screens 10 and 11 into
    one.  Switch mission references removed (S2 training covers inhibition only).
    """
    show_instructions(
        text="For the next set of missions, you can earn space treasure!",
        background_image=image_paths['standard_background']
    )
    show_instructions(
        text="\n\n\n\n\n\nIf you see these aliens at the top of the screen, they can deliver space treasure!",
        central_image=image_paths['reward_aliens'], central_pos=(0/1080, 375/1080), central_size=(600/1080, 350/1080)
    )
    show_instructions(
        text="For the upcoming missions, your goal is to get as much space treasure as you can. How much space treasure you get from the aliens depends on two things:\n\n WHICH MISSIONS YOU CHOOSE\n&\nHOW WELL YOU DO ON THE MISSIONS",
        background_image=image_paths['space_treasure_example']
    )
    show_instructions(
        text="If you don't complete the mission correctly or if you are too slow to complete the mission, you won't receive any space treasure, even if you see aliens on the planet.\n\nIf you didn't get treasure, or if you didn't get very much treasure, you might have made a mistake or were too slow to respond.",
        background_image=image_paths['incorrect']
    )
    show_instructions(
        text="Try to use how much space treasure you get from the aliens to help you decide which missions to complete and to improve how well you do on the missions.",
        background_image=image_paths['standard_background'],
        left_image=inhib_config.left_task_image, left_size=(225/1080, 225/1080),
        right_image=inhib_config.right_task_image, right_size=(225/1080, 225/1080)
    )
    show_instructions(
        text=f"Remember, in the {inhib_config.direction_text} mission, you judge which DIRECTION most of the atoms are moving on the screen.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.direction_task_image
    )
    show_instructions(
        text=f"Remember, in the {inhib_config.color_text} mission, you judge which COLOR most of the atoms are on the screen.",
        background_image=image_paths['standard_background'],
        central_image=inhib_config.color_task_image
    )
    show_instructions(
        text="\n\n\n\n\n\n\n\n\n\nIf you see these aliens at the top of the screen, they can deliver space treasure!\n\nIf you don't see any aliens before you pick a mission, you can't earn any space treasure.",
        central_image=image_paths['reward_aliens'], central_pos=(0/1080, 375/1080), central_size=(600/1080, 300/1080)
    )
    show_instructions(
        text="Are you ready?"
    )


def show_s2_switch_intro(switch_config, image_paths):
    """
    S2 switch-task intro (2 screens) shown after the inhibition test.

    Differs from S1's show_TS_mission_intro: wording says 'the other kinds of
    missions' rather than 'two more kinds of missions', reflecting that participants
    already practiced these in S1.
    """
    show_instructions(
        text=f"For the next part, you are going to play the other kinds of missions: the {switch_config.low_text} mission and the {switch_config.high_text} mission.\n\nThe missions look like this:",
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )
    show_instructions(
        text=f"In the {switch_config.low_text} mission and {switch_config.high_text} mission, you will need to sort pictures of blue and orange planets and rockets by their color or by their shape. The pictures look like this:",
        left_image=image_paths['orange_stims'], left_size=(400/1080, 400/1080), left_pos=(-200/1080, 0),
        right_image=image_paths['blue_stims'], right_size=(400/1080, 400/1080), right_pos=(200/1080, 0)
    )


def show_s2_switch_mission_explanations(switch_config, image_paths):
    """
    S2-only: 4 screens after mixed practice explaining the low vs high demand distinction.

    In S1, participants learn this distinction through familiarization trials.
    S2 has no familiarization, so these screens do the work explicitly.
    """
    show_instructions(
        text=f"Great! Now you're ready to start completing the {switch_config.low_text} mission and the {switch_config.high_text} mission.",
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )
    show_instructions(
        text=f"Remember, for both the {switch_config.low_text} mission and the {switch_config.high_text} mission, you'll need to sort the pictures by either their color or by their shape.",
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )
    show_instructions(
        text=f"In the {switch_config.low_text} mission, the rules you need to sort by will mostly repeat every time. The rules will stay mostly color or mostly shape.",
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )
    show_instructions(
        text=f"In the {switch_config.high_text} mission, the rules you need to sort by will mostly switch every time. The rules will switch between color and shape a lot.",
        left_image=switch_config.left_image, left_size=(300/1080, 300/1080), left_pos=(-250/1080, 0),
        right_image=switch_config.right_image, right_size=(300/1080, 300/1080), right_pos=(250/1080, 0)
    )


def show_s2_switch_test_instructions(switch_config, image_paths):
    """S2 switch-test free-choice instructions (3 screens)."""
    show_instructions(
        text="You get to choose which missions you want to complete.\n\nRemember, to choose the mission on the right, press the J key. To choose the mission on the left, press the F key.",
        left_image=switch_config.left_image_cue, left_size=(300/1080, 300/1080), left_pos=(-200/1080, 0),
        right_image=switch_config.right_image_cue, right_size=(300/1080, 300/1080), right_pos=(200/1080, 0)
    )
    show_instructions(
        text="If you begin to like one mission more than the other, feel free to choose that mission more often or even all the time.",
        left_image=switch_config.left_image_cue, left_size=(300/1080, 300/1080), left_pos=(-200/1080, 0),
        right_image=switch_config.right_image_cue, right_size=(300/1080, 300/1080), right_pos=(200/1080, 0)
    )
    show_instructions(
        text="Are you ready?"
    )
