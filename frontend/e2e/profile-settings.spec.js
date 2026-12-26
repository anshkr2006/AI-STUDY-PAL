import { expect, test } from "@playwright/test";
import zlib from "node:zlib";
import { fetchLatestTestEmail } from "./helpers/auth";

function makeValidPngBuffer(width = 32, height = 32) {
  const crcTable = new Uint32Array(256);
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    crcTable[n] = c >>> 0;
  }
  const crc32 = (buf) => {
    let c = 0xffffffff;
    for (let i = 0; i < buf.length; i += 1) {
      c = crcTable[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
    }
    return (c ^ 0xffffffff) >>> 0;
  };
  const chunk = (type, data) => {
    const len = Buffer.alloc(4);
    len.writeUInt32BE(data.length, 0);
    const typeBuf = Buffer.from(type, "ascii");
    const crcBuf = Buffer.alloc(4);
    crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
    return Buffer.concat([len, typeBuf, data, crcBuf]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  const rowSize = 1 + width * 3;
  const raw = Buffer.alloc(rowSize * height);
  for (let y = 0; y < height; y += 1) {
    const rowStart = y * rowSize;
    raw[rowStart] = 0;
    for (let x = 0; x < width; x += 1) {
      raw[rowStart + 1 + x * 3] = 30;
      raw[rowStart + 1 + x * 3 + 1] = 100;
      raw[rowStart + 1 + x * 3 + 2] = 220;
    }
  }
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", ihdr),
    chunk("IDAT", zlib.deflateSync(raw)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

test.describe("Phase 8H.4 Profile & Account Settings E2E", () => {
  test("Navigate via header dropdown -> edit name (live refresh) -> upload/crop/remove avatar -> change password", async ({
    page,
  }) => {
    const unique = `${Date.now()}_${Math.floor(Math.random() * 10000)}`;
    const email = `e2e_profile_${unique}@example.edu`;
    const initialPassword = "InitialPassword123!";
    const newPassword = "UpdatedPassword456!";

    // 1. Signup & OTP verify
    await page.goto("/signup");
    await page.locator("#signup-name").fill("Profile Student");
    await page.locator("#signup-email").fill(email);
    await page.locator("#signup-password").fill(initialPassword);
    await page.getByRole("button", { name: /create account/i }).click();
    await expect(page).toHaveURL(/\/verify-email/);

    const emailMsg = await fetchLatestTestEmail(page.request, email);
    const otp = emailMsg.text_body.match(/\b(\d{6})\b/)[1];
    await page.locator("#verify-otp-code").fill(otp);
    await page.getByRole("button", { name: /verify & activate account/i }).click();
    await expect(page).toHaveURL(/\/login/);

    // 2. Login -> Dashboard
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(initialPassword);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    // 3. Open top-right account menu -> Profile & Settings
    await page.getByRole("button", { name: /account menu for/i }).click();
    await page.getByRole("menuitem", { name: /profile & settings/i }).click();
    await expect(page).toHaveURL(/\/dashboard\/settings/);
    await expect(page.getByRole("heading", { name: /personal details/i })).toBeVisible();

    // 4. Edit full name with Unicode & verify immediate update
    const nameInput = page.locator("#profile-full-name");
    await nameInput.fill("José Álvarez");
    await page.getByRole("button", { name: /save changes/i }).click();
    await expect(page.getByText(/profile updated/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /account menu for josé álvarez/i })).toBeVisible();

    // 5. Upload PNG avatar -> crop dialog -> Save Photo -> persists across refresh -> Remove
    const fileInput = page.locator('input[type="file"][aria-label="Choose profile photo"]');
    await fileInput.setInputFiles({
      name: "avatar.png",
      mimeType: "image/png",
      buffer: makeValidPngBuffer(64, 64),
    });
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(page.getByRole("heading", { name: /adjust profile photo/i })).toBeVisible();
    await page.getByRole("button", { name: /save photo/i }).click();
    await expect(page.getByText(/profile photo updated/i)).toBeVisible();
    await expect(page.locator("main").getByAltText("José Álvarez avatar")).toBeVisible();

    await page.reload();
    await expect(page.locator("main").getByAltText("José Álvarez avatar")).toBeVisible();

    await page.getByRole("button", { name: /^remove$/i }).click();
    await expect(page.getByText(/profile photo removed/i)).toBeVisible();

    // 6. Change password (verify Update Password is disabled while current password is empty)
    await page.getByRole("button", { name: /change password/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    const updateBtn = page.getByRole("button", { name: /update password/i });
    await expect(updateBtn).toBeDisabled();
    await page.locator("#settings-new-password").fill(newPassword);
    await page.locator("#settings-confirm-password").fill(newPassword);
    await expect(updateBtn).toBeDisabled();
    await page.locator("#settings-current-password").fill(initialPassword);
    await expect(updateBtn).toBeEnabled();
    await updateBtn.click();
    await expect(page.getByText(/password updated successfully/i)).toBeVisible();

    // 7. Logout -> verify old password fails & new password succeeds
    await page.getByRole("button", { name: /account menu for/i }).click();
    await page.getByRole("menuitem", { name: /sign out/i }).click();
    await expect(page).toHaveURL(/\/login/);

    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(initialPassword);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page.getByRole("alert")).toBeVisible();

    await page.locator("#login-password").fill(newPassword);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);
  });
});
