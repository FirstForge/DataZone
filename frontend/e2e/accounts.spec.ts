import { test, expect, _electron, type Page } from "@playwright/test";
import { createServer, type Server } from "node:http";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
const origin = "http://127.0.0.1:15173";
const password = "correct-test-password-2026";
let model: Server, modelURL: string;
test.beforeAll(async () => {
  model = createServer(async (req, res) => {
    for await (const _ of req) {
      /* Consume request; no real model or paid provider. */
    }
    res.setHeader("Content-Type", "application/json");
    res.end(
      JSON.stringify(
        req.method === "GET"
          ? { data: [{ id: "ui-contract-model" }] }
          : {
              choices: [
                { message: { content: "界面验收星球围绕验收恒星运行 [1]。" } },
              ],
              model: "ui-contract-model",
            },
      ),
    );
  });
  await new Promise<void>((resolve) => model.listen(0, "127.0.0.1", resolve));
  const address = model.address();
  if (!address || typeof address === "string") throw new Error("model server");
  modelURL = `http://127.0.0.1:${address.port}`;
});
test.afterAll(async () => {
  await new Promise<void>((resolve) => model.close(() => resolve()));
});
async function login(page: Page) {
  await page.goto("/");
  await page.getByLabel("用户名", { exact: true }).fill("owner");
  await page.getByLabel("密码", { exact: true }).fill(password);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "用户菜单", exact: true }),
  ).toBeVisible();
}
async function settings(page: Page, tab: string) {
  await page.getByRole("button", { name: "用户菜单", exact: true }).click();
  await page.getByRole("menuitem", { name: /设置/ }).click();
  await page.getByRole("button", { name: tab, exact: true }).click();
}
async function knowledgeFlow(page: Page, label: string) {
  await settings(page, "模型与 API");
  await page.getByRole("button", { name: "添加连接", exact: true }).click();
  await page.getByLabel("连接名称", { exact: true }).fill(label + "本地模型");
  await page
    .getByLabel("接口协议", { exact: true })
    .selectOption("openai_chat");
  await page.getByLabel("认证方式", { exact: true }).selectOption("none");
  await page.getByLabel("API 基础地址", { exact: true }).fill(modelURL);
  await page.getByLabel("模型 ID", { exact: true }).fill("ui-contract-model");
  await page.getByLabel("连接本地 / 企业内网服务").check();
  await page.getByRole("button", { name: "保存连接", exact: true }).click();
  const card = page
    .locator(".model-profile-card")
    .filter({ hasText: label + "本地模型" });
  // Match the profile containing our connection even if other tests already saved one.
  await (
    (await card.count())
      ? card
      : page.locator(".model-profile").filter({ hasText: label + "本地模型" })
  )
    .getByRole("button", { name: "用于问答", exact: true })
    .click();
  await page.getByRole("button", { name: "返回会话", exact: true }).click();
  await page.getByRole("button", { name: "新建知识库", exact: true }).click();
  await page.getByLabel("名称", { exact: true }).fill(label + "资料库");
  await page.getByRole("button", { name: "创建知识库", exact: true }).click();
  await page.getByRole("button", { name: "上传资料", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "文字", exact: true }).click();
  await dialog.getByLabel("资料名称", { exact: true }).fill(label + "观测记录");
  await dialog
    .getByLabel("内容", { exact: true })
    .fill("界面验收星球｜围绕｜验收恒星\n界面验收星球围绕验收恒星运行。");
  await dialog
    .getByRole("button", { name: "添加到知识库", exact: true })
    .click();
  await expect(dialog).not.toBeVisible();
  const boot = await (
    await page.context().request.get(origin + "/api/bootstrap")
  ).json();
  const personal = boot.spaces.find(
    (s: { kind: string }) => s.kind === "personal",
  );
  await expect
    .poll(
      async () => {
        const data = await (
          await page
            .context()
            .request.get(origin + `/api/spaces/${personal.id}/overview`)
        ).json();
        return data.documents.find(
          (d: { title: string; status: string }) =>
            d.title === label + "观测记录",
        )?.status;
      },
      { timeout: 20000 },
    )
    .toBe("ready");
  await page
    .getByLabel("输入问题", { exact: true })
    .fill("界面验收星球围绕什么运行？");
  await page.getByRole("button", { name: "发送问题", exact: true }).click();
  await expect(
    page
      .locator(".message-content")
      .filter({ hasText: "界面验收星球围绕验收恒星运行" }),
  ).toBeVisible({ timeout: 20000 });
  await page
    .getByRole("button", { name: new RegExp(label + "观测记录") })
    .first()
    .click();
  await expect(page.getByRole("dialog")).toContainText(
    "界面验收星球｜围绕｜验收恒星",
  );
  await page.getByRole("button", { name: "关闭", exact: true }).click();
}
test("browser: real login, configure model, upload, answer, citation, invite and logout", async ({
  page,
  browser,
}) => {
  await login(page);
  await knowledgeFlow(page, "浏览器");
  await settings(page, "团队管理");
  await page.getByLabel("创建新团队", { exact: true }).fill("浏览器验收团队");
  await page.getByRole("button", { name: "创建团队", exact: true }).click();
  await page.getByRole("button", { name: "返回会话", exact: true }).click();
  await page.locator(".space-trigger").click();
  await page.getByRole("menuitem", { name: /浏览器验收团队/ }).click();
  await settings(page, "团队管理");
  await page.getByRole("button", { name: "生成邀请链接", exact: true }).click();
  const link = await page
    .getByLabel("一次性邀请链接", { exact: false })
    .inputValue();
  const context = await browser.newContext();
  const member = await context.newPage();
  await member.goto(link);
  await member.getByLabel("用户名", { exact: true }).fill("browser-invited");
  await member.getByLabel("显示名称", { exact: true }).fill("浏览器受邀成员");
  await member.getByLabel("密码", { exact: true }).fill(password);
  await member.getByRole("button", { name: "接受邀请", exact: true }).click();
  await expect(
    member.getByRole("button", { name: "用户菜单", exact: true }),
  ).toBeVisible();
  await member.getByRole("button", { name: "用户菜单", exact: true }).click();
  await member.getByRole("menuitem", { name: "退出登录", exact: true }).click();
  await expect(
    member.getByRole("button", { name: "登录", exact: true }),
  ).toBeVisible();
  await context.close();
  await page.getByRole("button", { name: "用户菜单", exact: true }).click();
  await page.getByRole("menuitem", { name: "退出登录", exact: true }).click();
  await login(page);
  await page.screenshot({
    path: ".runtime/browser-account-workflow.png",
    fullPage: true,
  });
});
test("desktop: server chooser, login and knowledge workflow", async () => {
  test.skip(
    process.env.DATAZONE_SKIP_DESKTOP === "1",
    "Desktop unavailable in this CI environment",
  );
  const profile = await mkdtemp(join(tmpdir(), "datazone-electron-test-"));
  const env = { ...process.env };
  delete env.DATAZONE_DEV;
  const app = await _electron.launch({
    args: [".", `--user-data-dir=${profile}`],
    env,
  });
  try {
    const page = await app.firstWindow();
    await page.getByLabel("服务器地址", { exact: true }).fill(origin);
    await page.getByRole("button", { name: "连接服务器", exact: true }).click();
    await page.waitForURL(origin + "/**");
    await page.getByLabel("用户名", { exact: true }).fill("owner");
    await page.getByLabel("密码", { exact: true }).fill(password);
    await page.getByRole("button", { name: "登录", exact: true }).click();
    await expect(
      page.getByRole("button", { name: "用户菜单", exact: true }),
    ).toBeVisible();
    await knowledgeFlow(page, "桌面");
    await page.screenshot({ path: ".runtime/desktop-account-workflow.png" });
  } finally {
    await app.close();
    await rm(profile, { recursive: true, force: true });
  }
});
