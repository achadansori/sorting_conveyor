"""OK / NG sorting cell: Gazebo, bridge, board wiring, virtual PLC, vision and operator panel."""
import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, SetEnvironmentVariable, Shutdown
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    share = Path(get_package_share_directory("openplc_gazebo"))
    world, cell = str(share / "worlds/sorting_cell.sdf"), str(share / "config/cell.yaml")
    gui, panel = LaunchConfiguration("gui"), LaunchConfiguration("panel")
    models = os.pathsep.join(
        q for q in (str(share / "models"), os.environ.get("GZ_SIM_RESOURCE_PATH")) if q
    )

    def option(name, default, description):
        return DeclareLaunchArgument(name, default_value=default, description=description)

    def arg(name, kind):
        return {name: ParameterValue(LaunchConfiguration(name), value_type=kind)}

    def gazebo(*args, condition):
        return ExecuteProcess(
            cmd=["gz", "sim", "-r", *args, world],
            condition=condition,
            output="screen",
            on_exit=Shutdown(),
        )

    return LaunchDescription([
        option("gui", "true", "false = Gazebo without window"),
        option("panel", "true", "operator panel"),
        option("autostart", "true", "press START when everything is ready"),
        option("belt_speed", "0.25", "m/s, at most 0.5"),
        option("ng_ratio", "0.3", "share of defective items, 0 - 1"),
        option("max_items", "0", "stop feeding after this many items, 0 = never"),
        option("seed", "0", "same number = same items, 0 = random"),
        SetEnvironmentVariable("GZ_SIM_RESOURCE_PATH", models),
        gazebo("--gui-config", str(share / "config/gui.config"), condition=IfCondition(gui)),
        gazebo("-s", "--headless-rendering", condition=UnlessCondition(gui)),
        Node(
            package="ros_gz_bridge",
            executable="parameter_bridge",
            parameters=[{"config_file": str(share / "config/bridge.yaml")}],
            arguments=["--ros-args", "--log-level", "warn"],
        ),
        Node(
            package="openplc_gazebo",
            executable="board_io.py",
            parameters=[cell, arg("autostart", bool)],
            output="screen",
        ),
        Node(
            package="openplc_gazebo",
            executable="item_feeder.py",
            parameters=[cell, arg("ng_ratio", float), arg("max_items", int), arg("seed", int)],
            output="screen",
            on_exit=Shutdown(),
        ),
        Node(
            package="openplc_control",
            executable="plc_node",
            parameters=[cell, arg("belt_speed", float)],
            output="screen",
        ),
        Node(package="openplc_control", executable="vision_node", output="screen"),
        Node(
            package="openplc_control",
            executable="panel_node",
            condition=IfCondition(panel),
            output="screen",
        ),
    ])
