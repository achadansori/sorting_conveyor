# Simulation only: where every item really ended up, compared with how it was made.
uint32 ok_in_ok_bin
uint32 ng_in_ng_bin
uint32 ok_in_ng_bin    # good item thrown away
uint32 ng_in_ok_bin    # bad item passed
uint32 lost            # fell on the floor or got stuck
