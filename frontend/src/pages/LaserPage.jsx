import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Group,
  NumberInput,
  Select,
  SimpleGrid,
  Stack,
  Switch,
  Text,
} from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { IconAlertTriangle, IconInfoCircle } from "@tabler/icons-react";

import { MetricCard } from "../components/MetricCard";
import { SectionCard } from "../components/SectionCard";
import { useDashboard } from "../hooks/useDashboard";
import { api } from "../lib/api";

function faultColor(label) {
  return label && label !== "no_fault" ? "red" : "teal";
}

export default function LaserPage() {
  const { data, error, refresh } = useDashboard(2000);
  const [powerMw, setPowerMw] = useState(80);
  const [currentA, setCurrentA] = useState(0.35);
  const [mode, setMode] = useState("constant_power");

  useEffect(() => {
    if (!data?.laser) {
      return;
    }
    if (Number.isFinite(data.laser.power_setpoint_mw) && data.laser.connected) {
      setPowerMw(data.laser.power_setpoint_mw);
    }
    if (Number.isFinite(data.laser.current_setpoint_a) && data.laser.connected) {
      setCurrentA(data.laser.current_setpoint_a);
    }
    if (data.laser.mode) {
      setMode(data.laser.mode);
    }
  }, [data]);

  const act = async (runner, successMessage) => {
    try {
      const result = await runner();
      if (result && result.success === false) {
        throw new Error(result.message || "激光器拒绝该操作");
      }
      notifications.show({ color: "teal", title: "操作成功", message: successMessage });
      await refresh();
    } catch (err) {
      notifications.show({
        color: "red",
        title: "激光器操作失败",
        message: err instanceof Error ? err.message : "未知错误",
      });
    }
  };

  const laser = data?.laser;
  const ledBadges = useMemo(() => {
    if (!laser?.leds) {
      return [];
    }
    return [
      { label: "POW", on: laser.leds.power },
      { label: "ON", on: laser.leds.laser_on },
      { label: "LOCK", on: laser.leds.laser_lock },
      { label: "ERR", on: laser.leds.error },
    ];
  }, [laser]);

  if (!data) {
    return (
      <Stack gap="md">
        <Text className="page-title">Cobolt 激光设置</Text>
        <Text c="dimmed">{error || "正在加载激光器状态..."}</Text>
      </Stack>
    );
  }

  return (
    <Stack gap="lg">
      <Group justify="space-between" align="flex-start">
        <div>
          <Text className="eyebrow">Laser</Text>
          <Text className="page-title">Cobolt Samba 调控</Text>
          <Text c="dimmed" maw={860}>
            官方 05-01 ASCII 协议的 Python 控制：开关、功率、恒功率/恒流、联锁与故障。默认型号
            0532-05-01-0500-700（532 nm / 500 mW / USB / CDRH）。
          </Text>
        </div>
        <Group gap="xs">
          <Badge variant="light" color={laser.connected ? "teal" : "gray"}>
            {laser.connected ? (laser.simulate ? "模拟已连接" : "真机已连接") : "未连接"}
          </Badge>
          <Badge variant="light" color={faultColor(laser.fault_label)}>
            {laser.fault_label || "no_fault"}
          </Badge>
        </Group>
      </Group>

      {error ? (
        <Alert variant="light" color="red" icon={<IconInfoCircle size={18} />}>
          {error}
        </Alert>
      ) : null}

      <Alert variant="light" color="orange" icon={<IconAlertTriangle size={18} />}>
        500 mW 532 nm 属于 Class 4。开光前确认快门、联锁和护目镜。CDRH 机型在联锁复位后还需要拨一次钥匙。
      </Alert>

      <SimpleGrid cols={{ base: 1, md: 4 }}>
        <MetricCard
          label="出光"
          value={laser.emission_on ? "ON" : "OFF"}
          hint={laser.connected ? laser.port : "先到设备页连接"}
        />
        <MetricCard
          label="设定功率"
          value={`${Number(laser.power_setpoint_mw || 0).toFixed(1)} mW`}
          hint={`上限 ${Number(laser.max_power_mw || 500).toFixed(0)} mW`}
        />
        <MetricCard
          label="内测功率"
          value={`${Number(laser.measured_power_mw || 0).toFixed(1)} mW`}
          hint={laser.mode === "constant_current" ? "恒流" : "恒功率"}
        />
        <MetricCard
          label="联锁"
          value={laser.interlock_open ? "断开" : "闭合"}
          hint={laser.serial_number || laser.model}
        />
      </SimpleGrid>

      <SectionCard
        title="功率与开关"
        description="这些命令走后端 Python（pyserial / 模拟器），不依赖 Cobolt Monitor。Monitor 与 Python 不要同时占用同一个 COM 口。"
        badge="pycobolt-compatible"
      >
        <Group mb="md" gap="xs">
          {ledBadges.map((item) => (
            <Badge key={item.label} variant="light" color={item.on ? "teal" : "gray"}>
              {item.label}
            </Badge>
          ))}
        </Group>

        <SimpleGrid cols={{ base: 1, md: 3 }}>
          <NumberInput
            label="功率 (mW)"
            min={0}
            max={Number(laser.max_power_mw || 500)}
            step={1}
            value={powerMw}
            onChange={(value) => setPowerMw(Number(value) || 0)}
          />
          <Select
            label="工作模式"
            value={mode}
            onChange={(value) => setMode(value || "constant_power")}
            data={[
              { value: "constant_power", label: "恒功率 cp" },
              { value: "constant_current", label: "恒流 ci" },
            ]}
          />
          <NumberInput
            label="电流设定 (A)"
            min={0}
            max={10}
            step={0.01}
            decimalScale={3}
            value={currentA}
            onChange={(value) => setCurrentA(Number(value) || 0)}
          />
        </SimpleGrid>

        <Group mt="md">
          <Button
            disabled={!laser.connected}
            onClick={() =>
              act(
                () =>
                  api.saveLaser({
                    power_mw: powerMw,
                    mode,
                    current_a: mode === "constant_current" ? currentA : null,
                  }),
                "功率 / 模式已写入",
              )
            }
          >
            应用设定
          </Button>
          <Button
            disabled={!laser.connected}
            variant="gradient"
            gradient={{ from: "orange", to: "red" }}
            onClick={() => act(() => api.saveLaser({ emission_on: true }), "已发送开光")}
          >
            开光
          </Button>
          <Button
            disabled={!laser.connected}
            color="gray"
            onClick={() => act(() => api.saveLaser({ emission_on: false }), "已关光")}
          >
            关光
          </Button>
          <Button
            disabled={!laser.connected}
            variant="light"
            onClick={() => act(() => api.saveLaser({ clear_fault: true }), "已发送清故障")}
          >
            清除故障
          </Button>
          <Button variant="light" onClick={() => act(() => api.laserStatus(), "状态已刷新")}>
            刷新状态
          </Button>
        </Group>

        <Text c="dimmed" size="sm" mt="md">
          {laser.product || "Cobolt"} · {laser.model} · {laser.wavelength_nm || 532} nm · 工作小时{" "}
          {Number(laser.hours || 0).toFixed(1)}
          {laser.last_error ? ` · 上次错误：${laser.last_error}` : ""}
        </Text>
      </SectionCard>
    </Stack>
  );
}
