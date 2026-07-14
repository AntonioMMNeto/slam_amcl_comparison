#!/usr/bin/env python
"""
pose_logger.py

No roda junto com o AMCL (ver launch/amcl.launch). Ele:
  1. Escuta /amcl_pose (pose estimada, com covariancia)
  2. Escuta /gazebo/model_states (ground truth do Gazebo)
  3. A cada nova pose do AMCL, casa com o ground truth mais recente
     e grava uma linha no CSV: tempo, x/y/theta estimados e reais.

O CSV e salvo em <output_dir>/<run_name>_poses.csv (ex: results/gmapping_poses.csv)
ao encerrar o node (Ctrl+C).
"""

import csv
import os
import rospy
import tf.transformations as tft
from geometry_msgs.msg import PoseWithCovarianceStamped
from gazebo_msgs.msg import ModelStates


class PoseLogger(object):
    def __init__(self):
        self.run_name = rospy.get_param("~run_name", "run")
        self.robot_model_name = rospy.get_param("~robot_model_name", "husky")
        self.output_dir = rospy.get_param("~output_dir", ".")

        self.latest_gt = None  # (x, y, theta, stamp)
        self.rows = []

        self.amcl_sub = rospy.Subscriber(
            "/amcl_pose", PoseWithCovarianceStamped, self.amcl_cb, queue_size=10
        )
        self.gt_sub = rospy.Subscriber(
            "/gazebo/model_states", ModelStates, self.gt_cb, queue_size=10
        )

        rospy.on_shutdown(self.save_csv)
        rospy.loginfo("[pose_logger] Iniciado para run '%s'. Aguardando /amcl_pose e /gazebo/model_states...", self.run_name)

    def gt_cb(self, msg):
        try:
            idx = msg.name.index(self.robot_model_name)
        except ValueError:
            # Nome do modelo nao encontrado ainda (ou nome diferente no seu mundo do Gazebo)
            return

        pose = msg.pose[idx]
        quat = (pose.orientation.x, pose.orientation.y,
                pose.orientation.z, pose.orientation.w)
        _, _, yaw = tft.euler_from_quaternion(quat)

        self.latest_gt = (pose.position.x, pose.position.y, yaw, rospy.Time.now().to_sec())

    def amcl_cb(self, msg):
        if self.latest_gt is None:
            rospy.logwarn_throttle(5.0,
                "[pose_logger] Ainda sem ground truth (checar robot_model_name='%s' em /gazebo/model_states)",
                self.robot_model_name)
            return

        p = msg.pose.pose
        quat = (p.orientation.x, p.orientation.y, p.orientation.z, p.orientation.w)
        _, _, yaw_est = tft.euler_from_quaternion(quat)

        x_gt, y_gt, yaw_gt, t_gt = self.latest_gt
        t_est = msg.header.stamp.to_sec()

        self.rows.append({
            "t": t_est,
            "x_est": p.position.x,
            "y_est": p.position.y,
            "theta_est": yaw_est,
            "x_gt": x_gt,
            "y_gt": y_gt,
            "theta_gt": yaw_gt,
        })

    def save_csv(self):
        if not self.rows:
            rospy.logwarn("[pose_logger] Nenhum dado coletado, nada foi salvo.")
            return

        if not os.path.isdir(self.output_dir):
            os.makedirs(self.output_dir)

        out_path = os.path.join(self.output_dir, "%s_poses.csv" % self.run_name)
        with open(out_path, "w") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "t", "x_est", "y_est", "theta_est", "x_gt", "y_gt", "theta_gt"
            ])
            writer.writeheader()
            for row in self.rows:
                writer.writerow(row)

        rospy.loginfo("[pose_logger] Salvo %d amostras em %s", len(self.rows), out_path)


if __name__ == "__main__":
    rospy.init_node("pose_logger")
    PoseLogger()
    rospy.spin()
