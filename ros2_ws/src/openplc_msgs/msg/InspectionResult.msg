# Answer of the vision computer for one camera trigger.
std_msgs/Header header    # stamp of the picture
uint32 picture            # running number of the picture
bool ok
string[] defects          # empty when ok
