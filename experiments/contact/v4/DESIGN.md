# v4 多功能末端方案选型与结构检查约定

本轮先确定空耗材的机械接口和自由度。沿用 XYZ 龙门和 Mini45 腕部传感器。选用同一定位板、两个可手动换装的头。A 头搬运和翻盖，B 头旋盖。两头互斥安装。控制器、真实驱动和带样本操作都不在本轮范围。

[结构选择](#choice) · [外表面约束](#keepout) · [工程检查](#checks) · [来源](#sources)

<a id="choice"></a>

## 为什么旋盖头单独换装

| 路线 | 取舍 |
|---|---|
| 让 WSG 50-110 和整个侧钩绕管旋转 | 146 mm 宽的本体和偏置钩扫过邻近工位，还要解决线缆扭转，暂不选用 |
| 单个紧凑转爪包办所有搬运 | Festo EHMD-50 每爪 15 mm，总调径 30 mm，无法用同一组指尖覆盖 10.8 mm 管和 85.48 mm 板 |
| 共用定位板，专用末端 | 保留宽行程搬运，旋转局限于小夹头，翻盖和螺纹盖的接触件分开。代价是切换前须停机换装和重标工具坐标 |

A 头沿用 [v3 搬运夹爪](../v3/README.md#rig)，在本体旁布置水平轴摇臂。开盖下钩只托住铰链对面的外凸耳，合盖上压片只压凸耳外表面。参考[摆盖专利 US20070110624A1，第 1 项](https://www.freepatentsonline.com/y2007/0110624.html)的外唇切向运动。采用侧向进退，保留独立防拔管座。翻盖时中央搬运指不夹管。

B 头采用[旋转夹爪 EHMD-50-RE-GE-15](https://ftp.festo.com/Public/PNEUMATIC/SOFTWARE_SERVICE/Documentation/2025/EN_US/EHMD_ENUS.PDF#page=20)外形包络、外圆 V 形夹块和独立止转座。参考同册第 4 页的随动思路，自行预留轴向浮动行程。第 22 页的 40 型支架不直接装到 50 型。旋盖由上夹头旋转，下座承受反扭矩。拆下的盖继续由原夹头从外侧保持。该工位不设接触内面的托盘。

<a id="keepout"></a>

## 接触边界

保护管口、盖内面、密封塞和螺纹内壁。任何工具或支座侵入保护体都应停止评审。盖本身与管口的设计配合单独处理。禁止以手指伸入盖腔、托底或将盖内面放在台面上来增加稳定性。几何避让不能证明无菌或排除液滴、磨屑等间接污染。

<a id="checks"></a>

## 怎样核验

用 [CadQuery 参数化实体与 STEP 装配](https://cadquery.readthedocs.io/en/latest/importexport.html)生成同源几何，在 Open CASCADE 上检查实体有效性、重叠和禁碰间距。导出后重新读取 STEP。工业装配复审可以使用 [SOLIDWORKS 动态间隙检查](https://help.solidworks.com/2026/english/SolidWorks/sldworks/t_Dynamic_Clearance_SWassy.htm?id=7.1.7.5)。本轮不使用未经授权的商用软件，也未导入第三方 CAD。

检查 1.5 和 2.0 mL 翻盖的侧向进入、开合、侧向退出和 15、50 mL 旋盖的夹持、轴向浮动和旋转净空。覆盖 96、384 孔板与 A 头侧挂件的避让。标称必须无保护体接触；另查 0.5 mm 安装误差。记录不满足项，不通过改判据消除异常。仅作几何检查，不由此推断开启力、拧紧力矩、密封性或真实成功率。

<a id="sources"></a>

## 参考资料

[原始耗材图号和哈希](../v3/sources.json) · [US20070110624A1](https://www.freepatentsonline.com/y2007/0110624.html) · [Festo EHMD 目录，2025 年 5 月，第 4、6–7、20–22、27 页](https://ftp.festo.com/Public/PNEUMATIC/SOFTWARE_SERVICE/Documentation/2025/EN_US/EHMD_ENUS.PDF) · [Zimmer 组合转爪](https://www.zimmer-group.com/en/service-contact/pre-sales/product-finder/system-showroom/system/automated-sample-handling-in-the-laboratory) · [Anvil 开源夹指分件参考](https://github.com/anvil-robotics/anvil-gripper-hw) · [v3 取放参数](../v3/parts.toml)
