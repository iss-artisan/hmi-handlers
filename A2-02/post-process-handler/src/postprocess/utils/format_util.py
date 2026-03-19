

def format_error_message(template, *args):
    '''格式化错误信息'''
    try:
        return template.format(*args)
    except Exception as e:
        return f"Error formatting message: {str(e)}"