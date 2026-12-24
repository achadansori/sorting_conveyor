cmake_minimum_required(VERSION 3.8)
project(openplc_msgs)

find_package(ament_cmake REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/BoardInputs.msg"
  "msg/BoardOutputs.msg"
  "msg/InspectionResult.msg"
  "msg/SorterStatus.msg"
  "msg/SortingScore.msg"
  DEPENDENCIES builtin_interfaces std_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
