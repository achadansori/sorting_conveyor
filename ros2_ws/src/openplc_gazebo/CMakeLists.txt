cmake_minimum_required(VERSION 3.8)
project(openplc_gazebo)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch models worlds DESTINATION share/${PROJECT_NAME})
install(PROGRAMS scripts/board_io.py scripts/item_feeder.py DESTINATION lib/${PROJECT_NAME})

ament_package()
