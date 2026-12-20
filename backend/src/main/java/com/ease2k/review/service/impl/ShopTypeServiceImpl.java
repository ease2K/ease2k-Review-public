package com.ease2k.review.service.impl;

import com.baomidou.mybatisplus.spring.service.impl.ServiceImpl;
import com.ease2k.review.entity.ShopType;
import com.ease2k.review.mapper.ShopTypeMapper;
import com.ease2k.review.service.IShopTypeService;
import org.springframework.stereotype.Service;

/**
 * 商铺类型服务实现
 */
@Service
public class ShopTypeServiceImpl extends ServiceImpl<ShopTypeMapper, ShopType> implements IShopTypeService {

}
