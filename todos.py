# [v] organize the serial messages than can be sent by the Arduino:
#    - define event types (TILE_DETECTED, BUTTON_PRESSED, ERROR, RESET, etc..) 
#    - specific events needs spesific info. For example:
#      a TILE_DETECTED event needs to include the tile's RFID and the slot index.
#      a BUTTON_PRESSED event needs to include the button index.
#      an error needs an error type and a description (maybe slot index, for example in tile release error, or if a tile went missing during holding).
#    - need to keep it in a shared file so the python code could access it too
#    - need a shared cpp method that will handle sending the events to the PI, so that all events will be sent in a uniform way.

# [v] organize the serial messages than can be sent by the PI

# [] make sure that the format of the uid of the rfid tage matches the current implementation in the `sendSlotEvent` cpp method.

# [] maybe get rid of the serial protocol stuff, and simply implement the parsing in the python (like in the connect4 project)

