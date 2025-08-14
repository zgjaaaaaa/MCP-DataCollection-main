"""
AI对话自动化脚本
使用Playwright自动化浏览器操作，向AI对话框发送指定的提示词
额外提供“桌面模式”：直接向当前IDE的AI聊天输入框粘贴并发送。
"""

import asyncio
import time
from playwright.async_api import async_playwright
import json

# 桌面自动化（用于向当前IDE的AI聊天输入框发送）
try:
    import pyautogui
    import pyperclip
    _desktop_import_error = None
except Exception as e:
    pyautogui = None
    pyperclip = None
    _desktop_import_error = e


class AIChatAutomation:
    def __init__(self):
        self.browser = None
        self.page = None
        self.frame = None  # 如果对话框在 iframe 中，将保存对应 Frame
        self._playwright = None  # 保存playwright实例，便于关闭
    
    async def start_browser(self, headless=False):
        """启动浏览器"""
        # 保存 playwright 实例，脚本结束时显式 stop，避免 Windows 上的管道资源告警
        self._playwright = await async_playwright().start()
        self.browser = await self._playwright.chromium.launch(headless=headless)
        self.page = await self.browser.new_page()
        
        # 设置较大的视口以便操作
        await self.page.set_viewport_size({"width": 1920, "height": 1080})
        
    async def navigate_to_ai_chat(self, url=None):
        """导航到AI对话页面"""
        if url:
            await self.page.goto(url)
        else:
            # 如果没有指定URL，可以根据实际情况修改这里
            print("请提供AI对话页面的URL")
            return False
        
        # 等待页面加载
        await self.page.wait_for_load_state('networkidle')
        return True

    async def set_iframe_context(self, iframe_selector: str):
        """若对话框在 iframe 中，设置 iframe 上下文"""
        try:
            iframe_el = await self.page.wait_for_selector(iframe_selector, timeout=10000)
            self.frame = await iframe_el.content_frame()
            if self.frame is None:
                print("未能获取到 iframe 的内容上下文")
                return False
            print(f"已切换到 iframe: {iframe_selector}")
            return True
        except Exception as e:
            print(f"设置 iframe 上下文失败: {e}")
            return False
    
    def _target(self):
        """返回当前操作目标（页面或iframe内页面）"""
        return self.frame or self.page

    async def send_to_ide_chat(self, message: str, countdown: int = 3):
        """桌面模式：请用户先选中IDE右侧AI输入框，随后自动粘贴并发送"""
        if pyautogui is None or pyperclip is None:
            detail = f" 详细: {repr(_desktop_import_error)}" if '_desktop_import_error' in globals() and _desktop_import_error else ""
            print("未安装桌面自动化依赖（pyautogui/pyperclip），请先安装" + detail)
            return False
        try:
            print("请把光标放到本IDE右侧AI对话输入框中（确保输入框获得焦点）...")
            for i in range(countdown, 0, -1):
                print(f"{i} 秒后自动粘贴并发送...")
                await asyncio.sleep(1)
            pyperclip.copy(message)
            await asyncio.sleep(0.1)
            pyautogui.hotkey('ctrl', 'v')
            await asyncio.sleep(0.2)
            pyautogui.press('enter')
            print("消息已通过桌面模式发送。")
            return True
        except Exception as e:
            print(f"桌面模式发送失败: {e}")
            return False
    
    async def find_chat_input(self, override_selector: str | None = None):
        """查找聊天输入框，优先使用传入的选择器"""
        target = self._target()
        if override_selector:
            try:
                el = await target.wait_for_selector(override_selector, timeout=5000)
                if el:
                    print(f"使用自定义输入框选择器: {override_selector}")
                    return override_selector
            except Exception as e:
                print(f"自定义输入框选择器不可用: {e}")
        
        # 常见的聊天输入框选择器（包含 contenteditable）
        possible_selectors = [
            'textarea[placeholder*="输入"]',
            'textarea[placeholder*="请输入"]',
            'textarea[placeholder*="消息"]',
            'input[placeholder*="输入"]',
            'input[placeholder*="请输入"]',
            '[data-testid="chat-input"]',
            '[id*="chat"]',
            '[class*="chat-input"]',
            '[class*="message-input"]',
            'div[contenteditable="true"]',
            'div[role="textbox"]',
            '.ProseMirror',
            'textarea',
            'input[type="text"]'
        ]
        
        for selector in possible_selectors:
            try:
                element = await target.wait_for_selector(selector, timeout=2000)
                if element:
                    print(f"找到输入框: {selector}")
                    return selector
            except:
                continue
        
        return None
    
    async def find_send_button(self, override_selector: str | None = None):
        """查找发送按钮，优先使用传入的选择器"""
        target = self._target()
        if override_selector:
            try:
                el = await target.wait_for_selector(override_selector, timeout=5000)
                if el:
                    print(f"使用自定义发送按钮选择器: {override_selector}")
                    return override_selector
            except Exception as e:
                print(f"自定义发送按钮选择器不可用: {e}")
        
        possible_selectors = [
            'button[type="submit"]',
            'button:has-text("发送")',
            'button:has-text("Send")',
            'button:has-text("提交")',
            '[data-testid="send-button"]',
            '[class*="send"]',
            '[class*="submit"]',
            'button[aria-label*="发送"]',
            'button[aria-label*="Send"]'
        ]
        
        for selector in possible_selectors:
            try:
                element = await target.wait_for_selector(selector, timeout=2000)
                if element:
                    print(f"找到发送按钮: {selector}")
                    return selector
            except:
                continue
        
        return None
    
    async def send_message_to_ai(
        self,
        message: str = "写一首关于春天的诗",
        input_selector_override: str | None = None,
        send_button_selector_override: str | None = None,
        enter_to_send: bool = False,
    ):
        """向AI发送消息（网页模式）"""
        target = self._target()
        try:
            # 查找输入框
            input_selector = await self.find_chat_input(input_selector_override)
            if not input_selector:
                print("未找到聊天输入框")
                return False
            
            input_loc = target.locator(input_selector).first
            # 先尝试点击聚焦
            await input_loc.click(timeout=5000)

            # 尝试清空与填入（对于contenteditable，fill也可工作；失败则回退为键入）
            try:
                await input_loc.fill("")
                await input_loc.fill(message)
            except Exception:
                await input_loc.click()
                await target.keyboard.press("Control+A")
                await target.keyboard.press("Backspace")
                await target.keyboard.type(message)
            
            print(f"已填入消息: {message}")
            
            # 等待一下让用户看到填入的内容
            await asyncio.sleep(1)
            
            # 发送
            if not enter_to_send:
                send_button_selector = await self.find_send_button(send_button_selector_override)
                if send_button_selector:
                    await target.click(send_button_selector)
                    print("消息已点击发送按钮发送")
                    return True
                # 如果未找到发送按钮则回退为回车发送
            await target.keyboard.press("Enter")
            print("已按Enter键发送消息")
            return True
            
        except Exception as e:
            print(f"发送消息时出错: {e}")
            return False
    
    async def close_browser(self):
        """关闭浏览器并停止playwright"""
        try:
            if self.page:
                try:
                    await self.page.close()
                except Exception:
                    pass
            if self.browser:
                try:
                    await self.browser.close()
                except Exception:
                    pass
        finally:
            if self._playwright:
                try:
                    await self._playwright.stop()
                except Exception:
                    pass
    
    async def run_automation(
        self,
        url: str | None = None,
        message: str = "写一首关于春天的诗",
        headless: bool = False,
        iframe_selector: str | None = None,
        input_selector: str | None = None,
        send_button_selector: str | None = None,
        enter_to_send: bool = False,
        desktop_mode: bool = False,
    ):
        """运行完整的自动化流程
        - desktop_mode=True: 桌面模式，直接把消息粘贴到当前IDE的AI输入框并发送
        - desktop_mode=False: 网页模式，通过Playwright在网页中操作
        """
        try:
            if desktop_mode:
                print("当前为桌面模式：将向本IDE右侧AI面板发送消息。")
                return await self.send_to_ide_chat(message)

            print("启动浏览器...")
            await self.start_browser(headless=headless)
            
            if url:
                print(f"导航到页面: {url}")
                success = await self.navigate_to_ai_chat(url)
                if not success:
                    return False
            else:
                print("请手动导航到AI对话页面，然后按Enter继续...")
                input()
            
            # 如果在 iframe 中，先切换上下文
            if iframe_selector:
                print(f"尝试切换到 iframe: {iframe_selector}")
                ok = await self.set_iframe_context(iframe_selector)
                if not ok:
                    return False
            
            print("正在查找对话框...")
            await asyncio.sleep(2)  # 给页面一些时间加载
            
            print("发送消息到AI...")
            success = await self.send_message_to_ai(
                message=message,
                input_selector_override=input_selector,
                send_button_selector_override=send_button_selector,
                enter_to_send=enter_to_send,
            )
            
            if success:
                print("自动化操作完成！")
                if not headless:
                    print("按Enter键关闭浏览器...")
                    input()
            else:
                print("自动化操作失败")
            
            return success
            
        except Exception as e:
            print(f"运行自动化时出错: {e}")
            return False
        finally:
            await self.close_browser()


async def main():
    """主函数"""
    automation = AIChatAutomation()
    
    # 使用桌面模式：直接把消息粘贴到当前IDE的AI聊天输入框
    use_desktop_mode = True

    # 网页模式参数（若 use_desktop_mode=False 时生效）
    ai_chat_url = None  # 例如: "https://your-ai-chat.example.com"
    iframe_css = None   # 若聊天框位于iframe内，则填入iframe选择器，例如: 'iframe#iframe-id'
    input_css = None    # 固定输入框选择器（可选）
    send_btn_css = None # 固定发送按钮选择器（可选）
    force_enter_to_send = False

    # 等待时间配置（秒）
    wait_between_prompts = 60  # 每个提示词之间的等待时间，默认60秒
    manual_confirmation = True  # 是否需要手动确认继续下一个提示词

    # 1. 读取JSON文件
    with open('top500_school_websites.json', 'r', encoding='utf-8') as file:
        data = json.load(file)

    # 2. 提取所有大学名到列表
    university_names = [school['school'] for school in data]

    print(f"=== AI对话自动化脚本 ===")
    print(f"总共需要处理 {len(university_names)} 所大学")
    print(f"等待模式: {'手动确认' if manual_confirmation else f'自动等待{wait_between_prompts}秒'}")
    print("=" * 50)

    for i, university_name in enumerate(university_names, 1):
        prompt_message = "打开"+university_name+"官网，提取其中二级学院的信息，并以excel格式保存在本地"
    
        show_browser = True  # 设置为False可以无头模式运行（网页模式）
        
        print(f"\n[{i}/{len(university_names)}] 正在处理: {university_name}")
        print(f"提示词: {prompt_message}")
        print("-" * 50)
        
        # 运行自动化
        success = await automation.run_automation(
            url=ai_chat_url,
            message=prompt_message,
            headless=not show_browser,
            iframe_selector=iframe_css,
            input_selector=input_css,
            send_button_selector=send_btn_css,
            enter_to_send=force_enter_to_send,
            desktop_mode=use_desktop_mode,
        )
        
        if not success:
            print(f"❌ 发送失败: {university_name}")
            if manual_confirmation:
                user_input = input("是否继续下一个大学？(y/n/quit): ").strip().lower()
                if user_input in ['n', 'no', 'quit', 'q']:
                    print("用户选择退出")
                    break
            continue
        
        print(f"✅ 已发送提示词: {university_name}")
        
        # 如果不是最后一个大学，则等待AI完成回答
        if i < len(university_names):
            if manual_confirmation:
                print(f"\n⏳ 请等待AI完成回答...")
                user_input = input("AI是否已完成回答？按Enter继续下一个，或输入'quit'退出: ").strip().lower()
                if user_input in ['quit', 'q']:
                    print("用户选择退出")
                    break
            else:
                print(f"⏳ 等待 {wait_between_prompts} 秒后发送下一个提示词...")
                await asyncio.sleep(wait_between_prompts)
    
    print(f"\n🎉 所有提示词处理完成！")
    print(f"总计处理: {len(university_names)} 所大学")



if __name__ == "__main__":
    # 直接运行脚本
    asyncio.run(main())
